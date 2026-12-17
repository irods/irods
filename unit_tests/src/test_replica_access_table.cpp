#include <catch2/catch_all.hpp>

#include "irods/replica_access_table.hpp"
#include "irods/irods_at_scope_exit.hpp"

#include <sys/types.h>
#include <unistd.h>

#include <atomic>
#include <string>
#include <thread>
#include <vector>

namespace rat = irods::experimental::replica_access_table;

struct access_info
{
    std::string token;
    int data_id;
    int replica_number;
    pid_t pid;
};

auto insert_new_entry(access_info& info) -> void;
auto append_to_entry(access_info& info, const std::string& token) -> void;

TEST_CASE("replica_access_table")
{
    std::vector<access_info> infos{
        {"", 12000, 3, 4000},
        {"", 12000, 3, 5000},
        {"", 12000, 2, 6000}
    };
    
    rat::init("irods_replica_access_table_test", 100'000);
    irods::at_scope_exit cleanup{[] { rat::deinit(); }};

    // Insert a new entry into the table.
    REQUIRE_NOTHROW(insert_new_entry(infos[0]));

    // Attempting to insert an entry that already exists generates an exception.
    REQUIRE_THROWS(insert_new_entry(infos[0]), "replica_access_table: Entry already exists");

    // Because the next entry is referencing the same replica, it must use the token returned
    // by the first call to insert.
    REQUIRE_NOTHROW(append_to_entry(infos[1], infos[0].token));

    // Insert a completely new entry because a different replica is being referenced.
    REQUIRE_NOTHROW(insert_new_entry(infos[2]));

    // Verify the token relationships.
    // Entries referencing the same data id and replica number must share the same token.
    REQUIRE(infos[0].token == infos[1].token);
    REQUIRE(infos[0].token != infos[2].token);

    // Erase a PID which does not exist in the replica access table. This should be a no-op.
    CHECK_NOTHROW(rat::erase_pid(7000));

    SECTION("erase and restore entry with single PID")
    {
        auto& info = infos[2];

        auto entry = rat::erase_pid(info.token, info.pid);
        REQUIRE(entry);

        auto [token, data_id, replica_number, pid] = *entry;
        REQUIRE_FALSE(rat::contains(data_id, replica_number));
        REQUIRE_FALSE(rat::contains(info.token, data_id, replica_number));

        rat::restore(*entry);
        REQUIRE(rat::contains(data_id, replica_number));
        REQUIRE(rat::contains(info.token, data_id, replica_number));
    }

    SECTION("erase and restore entry with multiple PIDs")
    {
        auto entry_1 = rat::erase_pid(infos[0].token, infos[0].pid);
        REQUIRE(entry_1);

        // Because there are two PIDs associated with the same (token, data_id, replica_number)
        // tuple, the entry still exists in the table. However, only one PID remains in the PID list.
        auto [token, data_id, replica_number, pid] = *entry_1;
        REQUIRE(rat::contains(data_id, replica_number));
        REQUIRE(rat::contains(infos[0].token, data_id, replica_number));

        // Erasing the last PID will cause the entry to be permanently deleted from the table.
        auto entry_2 = rat::erase_pid(infos[1].token, infos[1].pid);
        REQUIRE(entry_2);
        REQUIRE_FALSE(rat::contains(data_id, replica_number));
        REQUIRE_FALSE(rat::contains(infos[0].token, data_id, replica_number));

        // Show that the restore member function restores the previously removed entry.
        // Restoring the entry does not generate a new token.
        rat::restore(*entry_1);
        rat::restore(*entry_2);
        REQUIRE(rat::contains(data_id, replica_number));
        REQUIRE(rat::contains(infos[0].token, data_id, replica_number));
    }

    for (auto&& info : infos) {
        REQUIRE(rat::contains(info.data_id, info.replica_number));
        REQUIRE(rat::contains(info.token, info.data_id, info.replica_number));
    }

    for (auto&& info : infos) {
        rat::erase_pid(info.token, info.pid);
    }

    for (auto&& info : infos) {
        REQUIRE_FALSE(rat::contains(info.data_id, info.replica_number));
        REQUIRE_FALSE(rat::contains(info.token, info.data_id, info.replica_number));
    }
}

TEST_CASE("replica_access_table erase_pid_and_check_if_last")
{
    rat::init("irods_replica_access_table_test", 100'000);
    const irods::at_scope_exit cleanup{[] { rat::deinit(); }};

    const auto token = rat::create_new_entry(13000, 0, 4000);
    rat::append_pid(token, 13000, 0, 5000);
    rat::append_pid(token, 13000, 0, 6000);

    SECTION("only the last PID removed is reported as last")
    {
        CHECK_FALSE(rat::erase_pid_and_check_if_last(token, 5000));
        CHECK_FALSE(rat::erase_pid_and_check_if_last(token, 4000));
        CHECK(rat::contains(token, 13000, 0));

        // Removing the last PID removes the entry.
        CHECK(rat::erase_pid_and_check_if_last(token, 6000));
        CHECK_FALSE(rat::contains(13000, 0));
    }

    SECTION("a PID not in the entry is not removed")
    {
        CHECK_FALSE(rat::erase_pid_and_check_if_last(token, 7000));
        CHECK(rat::contains(token, 13000, 0));
    }

    SECTION("an unknown token is reported as last")
    {
        CHECK(rat::erase_pid_and_check_if_last("not-a-token", 4000));
        CHECK(rat::contains(token, 13000, 0));
    }

    for (const pid_t pid : {4000, 5000, 6000}) {
        rat::erase_pid(token, pid);
    }
}

TEST_CASE("replica_access_table erase_pid_and_check_if_last finds exactly one last PID when called concurrently")
{
    rat::init("irods_replica_access_table_test", 100'000);
    const irods::at_scope_exit cleanup{[] { rat::deinit(); }};

    constexpr int number_of_agents = 16;
    constexpr int iterations = 200;

    for (int i = 0; i < iterations; ++i) {
        const auto token = rat::create_new_entry(14000, 0, 1000);
        for (pid_t pid = 1001; pid < 1000 + number_of_agents; ++pid) {
            rat::append_pid(token, 14000, 0, pid);
        }

        std::atomic<int> agents_finding_no_other_agent{0};
        std::atomic<bool> go{false};

        std::vector<std::thread> agents;
        agents.reserve(number_of_agents);
        for (pid_t pid = 1000; pid < 1000 + number_of_agents; ++pid) {
            agents.emplace_back([&, pid] {
                while (!go) {
                    std::this_thread::yield();
                }
                if (rat::erase_pid_and_check_if_last(token, pid)) {
                    ++agents_finding_no_other_agent;
                }
            });
        }

        go = true;
        for (auto& agent : agents) {
            agent.join();
        }

        REQUIRE(agents_finding_no_other_agent == 1);
        REQUIRE_FALSE(rat::contains(14000, 0));
    }
}

auto insert_new_entry(access_info& info) -> void
{
    info.token = rat::create_new_entry(info.data_id, info.replica_number, info.pid);
}

auto append_to_entry(access_info& info, const std::string& token) -> void
{
    info.token = token;
    rat::append_pid(info.token, info.data_id, info.replica_number, info.pid);
}


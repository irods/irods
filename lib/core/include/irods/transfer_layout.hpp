#ifndef IRODS_TRANSFER_LAYOUT_HPP
#define IRODS_TRANSFER_LAYOUT_HPP

/// \file
///
/// \brief Functions for describing how a client splits a parallel upload.
///
/// A transfer layout is a JSON object describing the byte range each client thread writes:
///
/// \code{.js}
/// {
///     "size": 1073741824,
///     "parts": [
///         {"offset": 0, "length": 536870912},
///         {"offset": 536870912, "length": 536870912}
///     ]
/// }
/// \endcode
///
/// \p size, \p offset and \p length are in bytes. Each entry in \p parts belongs to one thread, so
/// the number of threads is the number of entries.
///
/// A client that writes a replica over several connections passes the layout as the value of
/// \c TRANSFER_LAYOUT_KW on every open of the replica, along with \c NUM_THREADS_KW and \c DATA_SIZE_KW.
/// The server validates the layout and stores it in the L1 descriptor so that resource plugins can use it.
/// Each connection writes one part, and the offset of its first write tells a resource plugin which part
/// that is.
///
/// Servers that do not support transfer layouts ignore the \c TRANSFER_LAYOUT_KW keyword.
///
/// \since 5.2.0

#include <nlohmann/json.hpp>

#include <cstdint>

struct DataObjInp;

namespace irods::transfer_layout
{
    /// Checks whether a transfer layout applies to an open.
    ///
    /// A layout describes a put, so it applies only to opens for writing with an oprType of
    /// PUT_OPR. The server ignores it for other opens, such as those it makes for replication or
    /// staging, which may inherit the keyword from the put's input.
    ///
    /// \param[in] _inp The open input.
    ///
    /// \return true if the layout applies, false otherwise.
    ///
    /// \since 5.2.0
    auto applies_to(const DataObjInp& _inp) -> bool;

    /// Builds a layout which splits \p _size bytes evenly over \p _number_of_threads threads,
    /// with the last thread receiving any remainder.
    ///
    /// This function does not check \p _number_of_threads against \c MAX_NUM_CONFIG_TRAN_THR,
    /// but validate_layout() rejects a layout with more parts than that, so the server will not
    /// accept it. This is the same thread limit that portal (high-port) transfers have always
    /// had, carried over to multi-1247 transfers that use a layout.
    ///
    /// \param[in] _size              The number of bytes in the transfer.
    /// \param[in] _number_of_threads The number of threads. Must be greater than zero and no
    ///                               more than \c MAX_NUM_CONFIG_TRAN_THR.
    ///
    /// \return The layout.
    ///
    /// \since 5.2.0
    auto make_layout(std::int64_t _size, int _number_of_threads) -> nlohmann::json;

    /// Checks that a layout is well formed and describes the expected transfer.
    ///
    /// The parts must be sorted by offset and must cover the range [0, \p _expected_size)
    /// exactly, with no gaps or overlaps. There must be at least one part and no more than
    /// \c MAX_NUM_CONFIG_TRAN_THR.
    ///
    /// \param[in] _layout                   The layout.
    /// \param[in] _expected_size            The number of bytes in the transfer.
    /// \param[in] _expected_number_of_parts The number of threads in the transfer.
    ///
    /// \return 0 if the layout is valid, SYS_INVALID_INPUT_PARAM otherwise.
    ///
    /// \since 5.2.0
    auto validate_layout(const nlohmann::json& _layout, std::int64_t _expected_size, int _expected_number_of_parts)
        -> int;
} // namespace irods::transfer_layout

#endif // IRODS_TRANSFER_LAYOUT_HPP

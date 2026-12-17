import filecmp
import os
import re
import sys
import socket
import tempfile
import time

if sys.version_info < (2, 7):
    import unittest2 as unittest
else:
    import unittest

from .. import lib
from . import session
from .. import test

SessionsMixin = session.make_sessions_mixin([('otherrods', 'apass')], [('alice', 'password'), ('anonymous', None)])

class Test_Iticket(SessionsMixin, unittest.TestCase):

    def setUp(self):
        super(Test_Iticket, self).setUp()
        self.admin = self.admin_sessions[0]
        self.user = self.user_sessions[0]
        self.anon = self.user_sessions[1]

    def tearDown(self):
        super(Test_Iticket, self).tearDown()

    def test_iticket_bad_subcommand(self):
        self.admin.assert_icommand('iticket badsubcommand', 'STDOUT_SINGLELINE', 'unrecognized command')

    @unittest.skipIf(test.settings.TOPOLOGY_FROM_RESOURCE_SERVER, "Skipping for now - needs investigation - issue 4931")
    def test_iticket_get_small(self):
        # Single buffer transfer
        self.ticket_get_test(1)

    @unittest.skip('This test does not work in CI, but passes locally')
    def test_iticket_get_large(self):
        # Triggers parallel transfer
        self.ticket_get_test(40000001)

    def ticket_get_test(self, size):
        filename = 'TicketTestFile'
        filepath = os.path.join(self.admin.local_session_dir, filename)
        lib.make_file(filepath, size)
        collection = self.admin.session_collection + '/dir'
        data_obj = collection + '/' + filename

        self.admin.assert_icommand('imkdir ' + collection)
        self.admin.assert_icommand('iput ' + filepath + ' ' + data_obj)
        self.admin.assert_icommand('ils -l ' + collection, 'STDOUT')
        self.user.assert_icommand('ils -l ' + collection, 'STDERR')
        self.anon.assert_icommand('ils -l ' + collection, 'STDERR')
        self.ticket_get_on(data_obj, data_obj)
        self.ticket_get_on(collection, data_obj)

        os.unlink(filepath)

    @unittest.skipIf(test.settings.TOPOLOGY_FROM_RESOURCE_SERVER, "Skipping for now - needs investigation - issue 4931")
    def test_iticket_put_small(self):
        # Single buffer transfer
        self.ticket_put_test(1)

    @unittest.skipIf(test.settings.TOPOLOGY_FROM_RESOURCE_SERVER, "Skipping for now - needs investigation - issue 4931")
    def test_iticket_put_large(self):
        # Triggers parallel transfer
        self.ticket_put_test(40000001)

    def ticket_put_test(self, size):
        filename = 'TicketTestFile'
        filepath = os.path.join(self.admin.local_session_dir, filename)
        lib.make_file(filepath, size)
        collection = self.admin.session_collection + '/dir'
        data_obj = collection + '/' + filename

        self.admin.assert_icommand('imkdir ' + collection)
        self.admin.assert_icommand('iput ' + filepath + ' ' + data_obj)
        self.admin.assert_icommand('ils -l ' + collection, 'STDOUT')
        self.user.assert_icommand('ils -l ' + collection, 'STDERR')
        self.anon.assert_icommand('ils -l ' + collection, 'STDERR')
        self.ticket_put_on(data_obj, data_obj, filepath)
        self.ticket_put_on(collection, data_obj, filepath)

        os.unlink(filepath)

    def ticket_get_on(self, ticket_target, data_obj):
        ticket = 'ticket'
        self.ticket_get_fail(ticket, data_obj)
        self.admin.assert_icommand('iticket create read ' + ticket_target + ' ' + ticket)
        self.admin.assert_icommand('iticket ls', 'STDOUT')
        self.ticket_get(ticket, data_obj)
        self.ticket_group_get(ticket, data_obj)
        self.ticket_user_get(ticket, data_obj)
        self.ticket_host_get(ticket, data_obj)
        self.ticket_expire_get(ticket, data_obj)

        self.admin.assert_icommand('iticket ls ' + ticket, 'STDOUT')

        #self.admin.assert_icommand('iticket delete ' + ticket)
        #self.admin.assert_icommand('iticket create read ' + ticket_target + ' ' + ticket)
        #self.ticket_uses_get(ticket, data_obj)
        #self.admin.assert_icommand('iticket delete ' + ticket)
        #self.admin.assert_icommand('iticket create read ' + ticket_target + ' ' + ticket)
        #self.ticket_uses_get(ticket, data_obj)

        self.admin.assert_icommand('iticket delete ' + ticket)

    def ticket_put_on(self, ticket_target, data_obj, filepath):
        ticket = 'faketicket'
        self.ticket_put_fail(ticket, data_obj, filepath)
        _, out, _ = self.admin.assert_icommand(['iticket', 'create', 'write', ticket_target], 'STDOUT_SINGLELINE', 'ticket:')
        ticket = out.rpartition(':')[2].rstrip('\n')
        assert len(ticket) == 15, ticket
        ticket_chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
        for c in ticket:
            assert c in ticket_chars, c
        self.admin.assert_icommand('iticket mod ' + ticket + ' write-file 0')
        self.admin.assert_icommand('iticket ls', 'STDOUT')
        self.ticket_put(ticket, data_obj, filepath)
        self.ticket_group_put(ticket, data_obj, filepath)
        self.ticket_user_put(ticket, data_obj, filepath)
        self.ticket_host_put(ticket, data_obj, filepath)
        self.ticket_expire_put(ticket, data_obj, filepath)

        self.admin.assert_icommand('iticket ls ' + ticket, 'STDOUT')

        #self.admin.assert_icommand('iticket delete ' + ticket)
        #self.admin.assert_icommand('iticket create write ' + ticket_target + ' ' + ticket)
        #self.ticket_uses_put(ticket, data_obj, filepath)
        #self.admin.assert_icommand('iticket delete ' + ticket)
        #self.admin.assert_icommand('iticket create write ' + ticket_target + ' ' + ticket)
        #self.admin.assert_icommand('iticket delete ' + ticket)
        #self.admin.assert_icommand('iticket create write ' + ticket_target + ' ' + ticket)
        #self.ticket_uses_put(ticket, data_obj, filepath)
        #self.ticket_bytes_put(ticket, data_obj)

        self.admin.assert_icommand('iticket delete ' + ticket)

    def ticket_get(self, ticket, data_obj):
        self.user.assert_icommand('iget -t ' + ticket + ' ' + data_obj + ' -', 'STDOUT')
        self.anon.assert_icommand('iget -t ' + ticket + ' ' + data_obj + ' -', 'STDOUT')
        self.user.assert_icommand('iget -t ' + ticket + ' ' + data_obj + ' -', 'STDOUT')
        self.anon.assert_icommand('iget -t ' + ticket + ' ' + data_obj + ' -', 'STDOUT')

    def ticket_put(self, ticket, data_obj, filepath):
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.anon.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.anon.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)

    def ticket_get_fail(self, ticket, data_obj):
        self.user.assert_icommand('iget -t ' + ticket + ' ' + data_obj + ' -', 'STDERR')
        self.anon.assert_icommand('iget -t ' + ticket + ' ' + data_obj + ' -', 'STDERR')

    def ticket_put_fail(self, ticket, data_obj, filepath):
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj, 'STDERR')
        self.anon.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj, 'STDERR')

    def ticket_uses_get(self, ticket, data_obj):
        self.admin.assert_icommand('iticket mod ' + ticket + ' uses 2')
        self.anon.assert_icommand('iget ' + data_obj + ' -', 'STDERR')
        self.anon.assert_icommand('iget -t ' + ticket + ' ' + data_obj + ' -', 'STDOUT')
        self.anon.assert_icommand('iget -t ' + ticket + ' ' + data_obj + ' -', 'STDOUT')
        self.anon.assert_icommand('iget -t ' + ticket + ' ' + data_obj + ' -', 'STDERR')
        self.admin.assert_icommand('iticket ls', 'STDOUT')
        self.admin.assert_icommand('iticket mod ' + ticket + ' uses 0')

    def ticket_uses_put(self, ticket, data_obj, filepath):
        self.admin.assert_icommand('iticket mod ' + ticket + ' write-file 3')
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj, 'STDERR')
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj, 'STDERR')
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj, 'STDERR')
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj, 'STDERR')
        self.admin.assert_icommand('iticket mod ' + ticket + ' write-file 6')
        self.admin.assert_icommand('iticket ls', 'STDOUT')
        self.anon.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.anon.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.anon.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.anon.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj, 'STDERR')
        self.admin.assert_icommand('iticket mod ' + ticket + ' write-file 0')
        self.admin.assert_icommand('iticket mod ' + ticket + ' uses 3')
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj, 'STDERR')
        self.admin.assert_icommand('iticket mod ' + ticket + ' uses 6')
        self.admin.assert_icommand('iticket ls', 'STDOUT')
        self.anon.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.anon.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.anon.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.anon.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj, 'STDERR')
        self.admin.assert_icommand('iticket mod ' + ticket + ' uses 0')

    def ticket_group_get(self, ticket, data_obj):
        group = 'group'
        self.admin.assert_icommand('iadmin mkgroup ' + group)
        self.admin.assert_icommand('iadmin atg ' + group + ' ' + self.user.username)
        self.admin.assert_icommand('iticket mod ' + ticket + ' add group ' + group)
        self.user.assert_icommand('iget -t ' + ticket + ' ' + data_obj + ' -', 'STDOUT')
        self.anon.assert_icommand('iget -t ' + ticket + ' ' + data_obj + ' -', 'STDERR')
        self.user.assert_icommand('iget -t ' + ticket + ' ' + data_obj + ' -', 'STDOUT')
        self.anon.assert_icommand('iget -t ' + ticket + ' ' + data_obj + ' -', 'STDERR')
        self.admin.assert_icommand('iticket mod ' + ticket + ' remove group ' + group)
        self.admin.assert_icommand('iadmin rfg ' + group + ' ' + self.user.username)
        self.admin.assert_icommand(['iadmin', 'rmgroup', group])

    def ticket_group_put(self, ticket, data_obj, filepath):
        group = 'group'
        self.admin.assert_icommand('iadmin mkgroup ' + group)
        self.admin.assert_icommand('iadmin atg ' + group + ' ' + self.user.username)
        self.admin.assert_icommand('iticket mod ' + ticket + ' add group ' + group)
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.anon.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj, 'STDERR')
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.anon.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj, 'STDERR')
        self.admin.assert_icommand('iticket mod ' + ticket + ' remove group ' + group)
        self.admin.assert_icommand('iadmin rfg ' + group + ' ' + self.user.username)
        self.admin.assert_icommand('iadmin rmgroup ' + group)

    def ticket_user_get(self, ticket, data_obj):
        self.admin.assert_icommand('iticket mod ' + ticket + ' add user ' + self.user.username)
        self.user.assert_icommand('iget -t ' + ticket + ' ' + data_obj + ' -', 'STDOUT')
        self.anon.assert_icommand('iget -t ' + ticket + ' ' + data_obj + ' -', 'STDERR')
        self.user.assert_icommand('iget -t ' + ticket + ' ' + data_obj + ' -', 'STDOUT')
        self.anon.assert_icommand('iget -t ' + ticket + ' ' + data_obj + ' -', 'STDERR')
        self.admin.assert_icommand('iticket mod ' + ticket + ' remove user ' + self.user.username)

    def ticket_user_put(self, ticket, data_obj, filepath):
        self.admin.assert_icommand('iticket mod ' + ticket + ' add user ' + self.user.username)
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.anon.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj, 'STDERR')
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.anon.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj, 'STDERR')
        self.admin.assert_icommand('iticket mod ' + ticket + ' remove user ' + self.user.username)

    def ticket_host_get(self, ticket, data_obj):
        host = lib.get_hostname()
        not_host = '0.0.0.0'
        self.admin.assert_icommand('iticket mod ' + ticket + ' add host ' + not_host)
        self.ticket_get_fail(ticket, data_obj)
        self.admin.assert_icommand('iticket mod ' + ticket + ' add host ' + host)
        self.ticket_get(ticket, data_obj)
        self.admin.assert_icommand('iticket mod ' + ticket + ' remove host ' + not_host)
        self.ticket_get(ticket, data_obj)
        self.admin.assert_icommand('iticket mod ' + ticket + ' remove host ' + host)

    def ticket_host_put(self, ticket, data_obj, filepath):
        host = lib.get_hostname()
        not_host = '0.0.0.0'
        self.admin.assert_icommand('iticket mod ' + ticket + ' add host ' + not_host)
        self.ticket_put_fail(ticket, data_obj, filepath)
        self.admin.assert_icommand('iticket mod ' + ticket + ' add host ' + host)
        self.ticket_put(ticket, data_obj, filepath)
        self.admin.assert_icommand('iticket mod ' + ticket + ' remove host ' + not_host)
        self.ticket_put(ticket, data_obj, filepath)
        self.admin.assert_icommand('iticket mod ' + ticket + ' remove host ' + host)

    def ticket_expire_get(self, ticket, data_obj):
        past_date = "1970-01-01"
        future_date = "2040-12-12"
        self.admin.assert_icommand('iticket mod ' + ticket + ' expire ' + past_date)
        self.ticket_get_fail(ticket, data_obj)
        self.admin.assert_icommand('iticket mod ' + ticket + ' expire ' + future_date)
        self.ticket_get(ticket, data_obj)
        self.admin.assert_icommand('iticket mod ' + ticket + ' expire 0')
        self.ticket_get(ticket, data_obj)

    def ticket_expire_put(self, ticket, data_obj, filepath):
        past_date = "1970-01-01"
        future_date = "2040-12-12"
        self.admin.assert_icommand('iticket mod ' + ticket + ' expire ' + past_date)
        self.ticket_put_fail(ticket, data_obj, filepath)
        self.admin.assert_icommand('iticket mod ' + ticket + ' expire ' + future_date)
        self.ticket_put(ticket, data_obj, filepath)
        self.admin.assert_icommand('iticket mod ' + ticket + ' expire 0')
        self.ticket_put(ticket, data_obj, filepath)

    def ticket_bytes_put(self, ticket, data_obj, filepath):
        lib.make_file(filepath, 2)
        self.admin.assert_icommand('iticket mod ' + ticket + ' write-byte 6')
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj, 'STDERR')
        self.admin.assert_icommand('iticket mod ' + ticket + ' write-byte 8')
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj, 'STDERR')
        self.admin.assert_icommand('iticket mod ' + ticket + ' write-byte 0')
        self.user.assert_icommand('iput -ft ' + ticket + ' ' + filepath + ' ' + data_obj)

    def test_ticket_read_apply_recursively__issue_3299(self):
        collname_1 = 'ticket_read_apply_recursively__issue_3299'
        collname_2 = 'subdir'
        collname_3 = 'subsubdir'
        filename_1 = '3299_test_file_1'
        filename_2 = '3299_test_file_2'
        filename_3 = '3299_test_file_3'
        ticket = 'ticket_3299'
        lib.make_file(filename_1, 1024, 'arbitrary')
        lib.make_file(filename_2, 1024, 'arbitrary')
        lib.make_file(filename_3, 1024, 'arbitrary')
        self.admin.assert_icommand(['icd', self.admin.session_collection])
        self.admin.assert_icommand(['imkdir', collname_1])
        self.admin.assert_icommand(['icd', collname_1])
        self.admin.assert_icommand(['imkdir', collname_2])
        self.admin.assert_icommand(['iput', '-f', filename_1])
        self.admin.assert_icommand(['icd', collname_2])
        self.admin.assert_icommand(['imkdir', collname_3])
        self.admin.assert_icommand(['iput', '-f', filename_2])
        self.admin.assert_icommand(['icd', collname_3])
        self.admin.assert_icommand(['iput', '-f', filename_3])
        self.admin.assert_icommand(['icd', self.admin.session_collection])
        self.admin.assert_icommand(['iticket', 'create', 'read', collname_1, ticket])
        self.admin.assert_icommand(['ils', '-r', self.admin.session_collection + '/' + collname_1], 'STDOUT_SINGLELINE', filename_3)
        self.user.assert_icommand(['ils', '-r', self.admin.session_collection + '/' + collname_1, '-t', ticket], 'STDOUT_SINGLELINE', filename_3)
        self.admin.assert_icommand(['iticket', 'delete', ticket])

    def test_ils_with_ticket_does_not_match_sibling_collection_with_common_prefix__issue_9081(self):
        try:
            # build paths
            ticketed_collection = os.path.join(self.admin.session_collection, 'ils-9081-project-x')
            child_collection = os.path.join(ticketed_collection, 'child')
            sibling_collection = os.path.join(self.admin.session_collection, 'ils-9081-project-x-sibling')
            ticket = 'ticket_ils_prefix__9081'

            # create targets and ticket as admin
            self.admin.assert_icommand(['imkdir', '-p', child_collection])
            self.admin.assert_icommand(['imkdir', sibling_collection])
            self.admin.assert_icommand(['iticket', 'create', 'read', ticketed_collection, ticket])

            # show ticket works for target and child as rodsuser
            self.user.assert_icommand(['ils', '-t', ticket, ticketed_collection], 'STDOUT', ticketed_collection)
            self.user.assert_icommand(['ils', '-t', ticket, child_collection], 'STDOUT', child_collection)

            # show rodsuser cannot list sibling
            ec, _, _ = self.user.assert_icommand(['ils', '-t', ticket, sibling_collection], 'STDERR', 'user lacks access permission')
            self.assertNotEqual(0, ec)

        finally:
            self.admin.run_icommand(['iticket', 'delete', ticket])

    def test_iget_with_ticket_does_not_match_sibling_collection_with_common_prefix__issue_9081(self):
        try:
            # build paths
            ticketed_collection = os.path.join(self.admin.session_collection, 'iget-9081-project-x')
            sibling_collection = os.path.join(self.admin.session_collection, 'iget-9081-project-x-sibling')
            ticketed_data_object = os.path.join(ticketed_collection, 'public.txt')
            sibling_data_object = os.path.join(sibling_collection, 'hidden.txt')
            ticket = 'ticket_iget_prefix__9081'

            # create targets and ticket as admin
            self.admin.assert_icommand(['imkdir', '-p', ticketed_collection])
            self.admin.assert_icommand(['imkdir', sibling_collection])
            self.admin.assert_icommand(['istream', 'write', ticketed_data_object], input='read me')
            self.admin.assert_icommand(['istream', 'write', sibling_data_object], input='hidden stuff')
            self.admin.assert_icommand(['iticket', 'create', 'read', ticketed_collection, ticket])

            # show ticket works for target as rodsuser
            self.user.assert_icommand(['iget', '-t', ticket, ticketed_data_object, '-'], 'STDOUT', 'read me')

            # show rodsuser cannot list sibling object
            ec, _, _ = self.user.assert_icommand(['iget', '-t', ticket, sibling_data_object, '-'], 'STDERR', '-317000 USER_INPUT_PATH_ERR')
            self.assertNotEqual(0, ec)

        finally:
            self.admin.run_icommand(['iticket', 'delete', ticket])

    def test_ticket_create_ticket_with_string_as_number__issue_3553(self):
        filename = '3553_test_file'
        lib.make_file(filename, 1024, 'arbitrary')
        ticketname = '23456'
        self.admin.assert_icommand('iput '+filename)
        self.admin.assert_icommand('iticket create write '+filename+' '+ticketname, 'STDERR_SINGLELINE', 'CAT_TICKET_INVALID')
        self.user.assert_icommand('iput '+filename)
        self.user.assert_icommand('iticket create write '+filename+' '+ticketname, 'STDERR_SINGLELINE', 'CAT_TICKET_INVALID')

    @unittest.skipIf(test.settings.TOPOLOGY_FROM_RESOURCE_SERVER, "Skipping for now - needs investigation - issue 4931")
    def test_iticket_get__issue_4387(self):
        filename = 'TicketTestFile'
        filepath = os.path.join(self.admin.local_session_dir, filename)
        lib.make_file(filepath, 1)
        parent_collection = self.admin.session_collection + '/inner'
        collection = parent_collection + '/outer'
        data_obj = collection + '/' + filename

        self.admin.assert_icommand('imkdir -p ' + collection)
        self.admin.assert_icommand('iput ' + filepath + ' ' + data_obj)
        self.admin.assert_icommand('ils -l ' + collection, 'STDOUT')
        self.user.assert_icommand('ils -l ' + collection, 'STDERR')
        self.anon.assert_icommand('ils -l ' + collection, 'STDERR')
        self.ticket_get_on(parent_collection, data_obj)

    def test_data_size_is_updated_after_overwriting_data_object_using_ticket__issue_4744(self):
        import codecs

        ticket = 'ticket_issue_4744'

        try:
            resc_name = 'issue_4744_resc'
            vault_path = tempfile.mkdtemp(suffix='_issue_4744')
            self.admin.assert_icommand(['iadmin', 'mkresc', resc_name, 'unixfilesystem', lib.get_hostname() + ':' + vault_path], 'STDOUT', ['unixfilesystem'])

            # Create a new data object.
            data_object = 'issue_4744.txt'
            self.user.assert_icommand(['istream', 'write', '-R', resc_name, data_object], input='foo123')
            self.user.assert_icommand(['iquest', "select DATA_SIZE where COLL_NAME = '{0}' and DATA_NAME = '{1}'".format(self.user.session_collection, data_object)],
                                      'STDOUT', ['DATA_SIZE = 6'])

            # Create a ticket for writing to the data object.
            self.user.assert_icommand(['iticket', 'create', 'write', data_object, ticket])

            # Read the contents of the data object using the ticket and verify that the returned
            # contents matches the expected sequence of bytes.
            out, _, ec = self.user.run_icommand(['iget', '-t', ticket, data_object, '-'])
            self.assertEqual(ec, 0)
            self.assertEqual('666f6f313233', codecs.encode(out.encode(), encoding='hex').decode())

            def overwrite_and_verify(data, data_hex_encoding):
                # Create a new file. This will be used to overwrite the data object.
                f = tempfile.NamedTemporaryFile(delete=False)
                f.write(data.encode())
                f.close()

                # Overwrite the data object with new data and verify that the size is what we expect.
                self.user.assert_icommand(['iput', '-ft', ticket, '-R', resc_name, f.name, data_object])
                self.user.assert_icommand(['iquest', "select DATA_SIZE where COLL_NAME = '{0}' and DATA_NAME = '{1}'".format(self.user.session_collection, data_object)],
                                          'STDOUT', ['DATA_SIZE = ' + str(len(data))])

                # Read the contents of the data object using the ticket and verify that the returned
                # contents matches the expected sequence of bytes.
                out, _, ec = self.user.run_icommand(['iget', '-t', ticket, data_object, '-'])
                self.assertEqual(ec, 0)
                self.assertEqual(data_hex_encoding, codecs.encode(out.encode(), encoding='hex').decode())

                # Get the physical path of the replica and compare its contents to the expected hex encoding.
                gql = "select DATA_PATH where COLL_NAME = '{0}' and DATA_NAME = '{1}'".format(self.user.session_collection, data_object)
                out, _, ec = self.user.run_icommand(['iquest', '%s', gql])
                self.assertEqual(ec, 0)
                with open(out.strip(), 'r') as f:
                    self.assertEqual(data_hex_encoding, codecs.encode(f.read().encode(), encoding='hex').decode())

            # Overwrite the data object with a smaller file.
            temp_file_contents = 'bar'
            overwrite_and_verify(temp_file_contents, '626172')

            # Overwrite the data object with a larger file.
            temp_file_contents = 'barbar123'
            overwrite_and_verify(temp_file_contents, '626172626172313233')
        finally:
            self.user.run_icommand(['iticket', 'delete', ticket])
            self.user.run_icommand(['irm', '-f', data_object])
            self.admin.run_icommand(['iadmin', 'rmresc', resc_name])

    def test_write_byte_count_is_updated_when_data_size_does_not_change__issue_2719(self):
        def do_test_write_byte_count_updated(self, filesize):
            name = 'issue_2719'
            ticket = 'ticket_' + name
            local_file = os.path.join(self.admin.local_session_dir, name + '.txt')
            logical_path = os.path.join(self.admin.session_collection, name)

            try:
                write_byte_limit = filesize * 2

                if not os.path.exists(local_file):
                    lib.make_file(local_file, filesize)

                # Create a new data object.
                self.admin.assert_icommand(['iput', local_file, logical_path])
                self.admin.assert_icommand(['iquest', '%s', "select DATA_SIZE where COLL_NAME = '{0}' and DATA_NAME = '{1}'".format(
                                           os.path.dirname(logical_path), os.path.basename(logical_path))],
                                           'STDOUT', str(filesize))

                # Create a ticket for writing to the data object.
                self.admin.assert_icommand(['iticket', 'create', 'write', logical_path, ticket])
                self.admin.assert_icommand(['iticket', 'mod', ticket, 'write-bytes', str(write_byte_limit)])

                # verify ticket information in the catalog
                out, err, ec = self.admin.run_icommand(['iquest', '%s...%s', "select TICKET_WRITE_BYTE_COUNT, TICKET_WRITE_BYTE_LIMIT where TICKET_STRING = '{}'".format(ticket)])
                self.assertEqual(ec, 0)
                self.assertEqual(len(err), 0)

                write_byte_count = out.split('...')[0]
                stored_write_byte_limit = out.split('...')[1]
                self.assertEqual(int(write_byte_count), 0)
                self.assertEqual(int(stored_write_byte_limit), write_byte_limit)

                # overwrite with the same file and ensure that the write byte count updates
                self.user.assert_icommand(['iput', '-f', '-t', ticket, local_file, logical_path])
                out, err, ec = self.admin.run_icommand(['iquest', '%s...%s', "select TICKET_WRITE_FILE_COUNT, TICKET_WRITE_BYTE_COUNT where TICKET_STRING = '{}'".format(ticket)])
                self.assertEqual(ec, 0)
                self.assertEqual(len(err), 0)

                write_file_count = out.split('...')[0]
                write_byte_count = out.split('...')[1]
                self.assertEqual(int(write_file_count), 1)
                self.assertEqual(int(write_byte_count), filesize)

            finally:
                self.admin.run_icommand(['iticket', 'delete', ticket])
                self.admin.run_icommand(['irm', '-f', logical_path])
                if os.path.exists(local_file):
                    os.unlink(local_file)

        do_test_write_byte_count_updated(self, 1024) # 1 KiB
        do_test_write_byte_count_updated(self, 40 * 1024 * 1024) #40 MiB

    @unittest.skip('The server counts a ticket\'s uses per agent, so a put over several connections counts several writes.')
    def test_large_put_with_ticket_and_multi_connection_counts_one_write(self):
        # iput --multi-connection sets the ticket on each of its connections. The put should count
        # as one write, but each agent counts its own (see previousDataId1 in the database plugin).
        name = 'test_large_put_with_ticket_and_multi_connection_counts_one_write'
        ticket = 'ticket_multi_connection'
        local_file = os.path.join(self.admin.local_session_dir, name)
        logical_path = os.path.join(self.admin.session_collection, name)

        try:
            lib.make_file(local_file, 40000000)
            self.admin.assert_icommand(['iput', local_file, logical_path])
            self.admin.assert_icommand(['iticket', 'create', 'write', logical_path, ticket])
            self.admin.assert_icommand(['iticket', 'mod', ticket, 'write-file', '1'])

            out, err, ec = self.user.run_icommand(['iput', '-V', '-f', '-t', ticket, '--multi-connection', local_file, logical_path])
            self.assertEqual(0, ec, err)
            self.assertIn('Parallel put:', out)

            out, _, ec = self.admin.run_icommand(['iquest', '%s', "select TICKET_WRITE_FILE_COUNT where TICKET_STRING = '{}'".format(ticket)])
            self.assertEqual(0, ec)
            self.assertEqual(1, int(out.strip()))

            self.user.assert_icommand(['iput', '-f', '-t', ticket, '--multi-connection', local_file, logical_path],
                                      'STDERR', ['-896000 CAT_TICKET_WRITE_USES_EXCEEDED'])

        finally:
            self.admin.run_icommand(['iticket', 'delete', ticket])
            self.admin.run_icommand(['irm', '-f', logical_path])
            if os.path.exists(local_file):
                os.unlink(local_file)

    def test_large_put_with_ticket_and_multi_connection(self):
        # iput --multi-connection sets the ticket on each of its connections, so a user with access
        # only through the ticket can write each part.
        name = 'test_large_put_with_ticket_and_multi_connection'
        ticket = 'ticket_multi_connection_put'
        local_file = os.path.join(self.admin.local_session_dir, name)
        retrieved_file = local_file + '.get'
        logical_path = os.path.join(self.admin.session_collection, name)

        try:
            lib.make_file(local_file, 40000000, 'arbitrary')
            self.admin.assert_icommand(['iput', local_file, logical_path])
            self.admin.assert_icommand(['iticket', 'create', 'write', logical_path, ticket])
            self.user.assert_icommand(['iput', '-f', local_file, logical_path], 'STDERR', 'CAT_NO_ACCESS_PERMISSION')

            self.user.assert_icommand(['iput', '-V', '-f', '-N', '4', '-t', ticket, '--multi-connection', local_file, logical_path],
                                      'STDOUT_SINGLELINE', 'Parallel put: NumThreads=4')
            self.admin.assert_icommand(['ils', '-l', logical_path], 'STDOUT_SINGLELINE', [' & ', '40000000'])
            self.admin.assert_icommand(['iget', '-f', logical_path, retrieved_file])
            self.assertTrue(filecmp.cmp(local_file, retrieved_file, shallow=False))

        finally:
            self.admin.run_icommand(['iticket', 'delete', ticket])
            self.admin.run_icommand(['irm', '-f', logical_path])
            for f in [local_file, retrieved_file]:
                if os.path.exists(f):
                    os.unlink(f)

    def test_iticket_allows_rodsadmins_to_delete_tickets_created_by_other_users__issue_5933(self):
        # Create a ticket for a data object.
        data_object = 'foo.issue_5933'
        self.user.assert_icommand(['itouch', data_object])
        _, out, _ = self.user.assert_icommand(['iticket', 'create', 'read', data_object], 'STDOUT', ['ticket:'])

        # Capture the actual ticket value.
        ticket_string = out.strip().split(':')[1]

        # Show that without -M (i.e. the admin flag), no user can delete another user's ticket.
        self.admin.assert_icommand(['iticket', 'delete', ticket_string], 'STDERR', ['-890000 CAT_TICKET_INVALID'])

        # Show that including -M allows a rodsadmin to delete tickets created by other users.
        self.admin.assert_icommand(['iticket', '-M', 'delete', ticket_string])

        # Show that the ticket was actually deleted.
        self.user.assert_icommand(['iticket', 'ls', ticket_string])
        self.user.assert_icommand(['iticket', 'ls'])

    def test_iticket_allows_rodsadmins_to_modify_tickets_created_by_other_users__issue_5933_6126(self):
        # Create a ticket for a data object.
        data_object = 'foo.issue_5933'
        self.user.assert_icommand(['itouch', data_object])
        _, out, _ = self.user.assert_icommand(['iticket', 'create', 'read', data_object], 'STDOUT', ['ticket:'])

        # Capture the actual ticket value.
        ticket_string = out.strip().split(':')[1]

        # Change the use limit.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses limit: 0'])
        self.admin.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'uses', '999'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses limit: 999'])

        # Change the expiration timestamp.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['expire time: none'])
        self.admin.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'expire', '2100-01-01.23:00:00'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['expire time: 2100-01-01.23:00:00'])

        # Remove the expiration timestamp using an empty string.
        self.admin.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'expire', ''])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['expire time: none'])

        # Change the expiration timestamp using seconds since epoch.
        self.admin.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'expire', '7258201200'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['expire time: 2200-01-01.23:00:00'])

        # Remove the expiration timestamp using the value zero.
        self.admin.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'expire', '0'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['expire time: none'])

        # Change the write-file limit.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file limit: 10'])
        self.admin.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'write-file', '999'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file limit: 999'])

        # Change the write-bytes limit.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write byte limit: 0'])
        self.admin.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'write-bytes', '999'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write byte limit: 999'])

        # Add an allowed user to the ticket.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No user restrictions'])
        self.admin.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'add', 'user', self.admin.username])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['restricted-to user: ' + self.admin.username])

        # Remove the allowed user from the ticket.
        self.admin.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'remove', 'user', self.admin.username])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No user restrictions'])

        # Add an allowed host to the ticket.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No host restrictions'])
        self.admin.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'add', 'host', 'irods.org'])
        # We don't check the value associated with the host value because the server resolves the hostname
        # to an IP address and IP addresses can change.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['restricted-to host: '])

        # Remove the allowed host from the ticket.
        self.admin.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'remove', 'host', 'irods.org'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No host restrictions'])

        # Add an allowed group to the ticket.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No group restrictions'])
        self.admin.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'add', 'group', 'public'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['restricted-to group: public'])

        # Remove the allowed group from the ticket.
        self.admin.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'remove', 'group', 'public'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No group restrictions'])

    def test_iticket_allows_rodsusers_to_modify_properties_of_their_tickets__issue_6126(self):
        # Create a ticket for a data object.
        data_object = 'foo.issue_5933'
        self.user.assert_icommand(['itouch', data_object])
        _, out, _ = self.user.assert_icommand(['iticket', 'create', 'read', data_object], 'STDOUT', ['ticket:'])

        # Capture the actual ticket value.
        ticket_string = out.strip().split(':')[1]

        # Change the use limit.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses limit: 0'])
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'uses', '999'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses limit: 999'])

        # Change the expiration timestamp.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['expire time: none'])
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'expire', '2100-01-01.23:00:00'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['expire time: 2100-01-01.23:00:00'])

        # Remove the expiration timestamp using an empty string.
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'expire', ''])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['expire time: none'])

        # Change the expiration timestamp using seconds since epoch.
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'expire', '7258201200'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['expire time: 2200-01-01.23:00:00'])

        # Remove the expiration timestamp using the value zero.
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'expire', '0'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['expire time: none'])

        # Change the write-file limit.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file limit: 10'])
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'write-file', '999'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file limit: 999'])

        # Change the write-bytes limit.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write byte limit: 0'])
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'write-bytes', '999'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write byte limit: 999'])

        # Add an allowed user to the ticket.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No user restrictions'])
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'add', 'user', self.admin.username])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['restricted-to user: ' + self.admin.username])

        # Remove the allowed user from the ticket.
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'remove', 'user', self.admin.username])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No user restrictions'])

        # Add an allowed host to the ticket.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No host restrictions'])
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'add', 'host', 'irods.org'])
        # We don't check the value associated with the host value because the server resolves the hostname
        # to an IP address and IP addresses can change.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['restricted-to host: '])

        # Remove the allowed host from the ticket.
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'remove', 'host', 'irods.org'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No host restrictions'])

        # Add an allowed group to the ticket.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No group restrictions'])
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'add', 'group', 'public'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['restricted-to group: public'])

        # Remove the allowed group from the ticket.
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'remove', 'group', 'public'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No group restrictions'])

    def test_iticket_does_not_allow_rodsusers_to_modify_tickets_created_by_other_users(self):
        # Create a ticket for a data object.
        data_object = 'foo'
        self.admin.assert_icommand(['itouch', data_object])
        _, out, _ = self.admin.assert_icommand(['iticket', 'create', 'read', data_object], 'STDOUT', ['ticket:'])

        # Capture the actual ticket value.
        ticket_string = out.strip().split(':')[1]

        # Show that changing the use limit is not allowed.
        self.admin.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses limit: 0'])
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'uses', '999'], 'STDERR', ['CAT_TICKET_INVALID'])
        self.admin.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses limit: 0'])

        # Show that changing the expiration timestamp is not allowed.
        self.admin.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['expire time: none'])
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'expire', '2100-01-01.23:00:00'], 'STDERR', ['CAT_TICKET_INVALID'])
        self.admin.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['expire time: none'])

        # Show that changing the write-file limit is not allowed.
        self.admin.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file limit: 10'])
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'write-file', '999'], 'STDERR', ['CAT_TICKET_INVALID'])
        self.admin.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file limit: 10'])

        # Show that changing the write-bytes limit is not allowed.
        self.admin.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write byte limit: 0'])
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'write-bytes', '999'], 'STDERR', ['CAT_TICKET_INVALID'])
        self.admin.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write byte limit: 0'])

        # Show that adding an allowed user to the ticket is not allowed.
        self.admin.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No user restrictions'])
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'add', 'user', self.admin.username], 'STDERR', ['CAT_TICKET_INVALID'])
        self.admin.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No user restrictions'])

        # Show that removing an allowed user from the ticket is not allowed.
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'remove', 'user', self.admin.username], 'STDERR', ['CAT_TICKET_INVALID'])
        self.admin.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No user restrictions'])

        # Show that adding an allowed host to the ticket is not allowed.
        self.admin.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No host restrictions'])
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'add', 'host', 'irods.org'], 'STDERR', ['CAT_TICKET_INVALID'])
        self.admin.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No host restrictions'])

        # Show that removing an allowed host from the ticket is not allowed.
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'remove', 'host', 'irods.org'], 'STDERR', ['CAT_TICKET_INVALID'])
        self.admin.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No host restrictions'])

        # Show that adding an allowed group to the ticket is not allowed.
        self.admin.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No group restrictions'])
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'add', 'group', 'public'], 'STDERR', ['CAT_TICKET_INVALID'])
        self.admin.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No group restrictions'])

        # Show that removing an allowed group from the ticket is not allowed.
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'remove', 'group', 'public'], 'STDERR', ['CAT_TICKET_INVALID'])
        self.admin.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No group restrictions'])

    def test_iticket_does_not_allow_rodsusers_to_use_admin_option(self):
        # Create a ticket for a data object.
        data_object = 'foo'
        self.user.assert_icommand(['itouch', data_object])
        _, out, _ = self.user.assert_icommand(['iticket', 'create', 'read', data_object], 'STDOUT', ['ticket:'])

        # Capture the actual ticket value.
        ticket_string = out.strip().split(':')[1]

        # Show that changing the use limit is not allowed.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses limit: 0'])
        self.user.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'uses', '999'], 'STDERR', ['CAT_INSUFFICIENT_PRIVILEGE_LEVEL'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses limit: 0'])

        # Show that changing the expiration timestamp is not allowed.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['expire time: none'])
        self.user.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'expire', '2100-01-01.23:00:00'], 'STDERR', ['CAT_INSUFFICIENT_PRIVILEGE_LEVEL'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['expire time: none'])

        # Show that changing the write-file limit is not allowed.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file limit: 10'])
        self.user.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'write-file', '999'], 'STDERR', ['CAT_INSUFFICIENT_PRIVILEGE_LEVEL'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file limit: 10'])

        # Show that changing the write-bytes limit is not allowed.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write byte limit: 0'])
        self.user.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'write-bytes', '999'], 'STDERR', ['CAT_INSUFFICIENT_PRIVILEGE_LEVEL'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write byte limit: 0'])

        # Show that adding an allowed user to the ticket is not allowed.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No user restrictions'])
        self.user.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'add', 'user', self.admin.username], 'STDERR', ['CAT_INSUFFICIENT_PRIVILEGE_LEVEL'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No user restrictions'])

        # Show that removing an allowed user from the ticket is not allowed.
        self.user.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'remove', 'user', self.admin.username], 'STDERR', ['CAT_INSUFFICIENT_PRIVILEGE_LEVEL'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No user restrictions'])

        # Show that adding an allowed host to the ticket is not allowed.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No host restrictions'])
        self.user.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'add', 'host', 'irods.org'], 'STDERR', ['CAT_INSUFFICIENT_PRIVILEGE_LEVEL'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No host restrictions'])

        # Show that removing an allowed host from the ticket is not allowed.
        self.user.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'remove', 'host', 'irods.org'], 'STDERR', ['CAT_INSUFFICIENT_PRIVILEGE_LEVEL'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No host restrictions'])

        # Show that adding an allowed group to the ticket is not allowed.
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No group restrictions'])
        self.user.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'add', 'group', 'public'], 'STDERR', ['CAT_INSUFFICIENT_PRIVILEGE_LEVEL'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No group restrictions'])

        # Show that removing an allowed group from the ticket is not allowed.
        self.user.assert_icommand(['iticket', '-M', 'mod', ticket_string, 'remove', 'group', 'public'], 'STDERR', ['CAT_INSUFFICIENT_PRIVILEGE_LEVEL'])
        self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['No group restrictions'])

    def test_write_tickets_for_collections_allow_creation_of_data_objects__issue_5913(self):
        ticket_name = 'issue_5913_ticket'
        filename = 'issue_5913_file'

        try:
            # Create a write ticket for the rodsadmin's session collection.
            self.admin.assert_icommand(['iticket', 'create', 'write', self.admin.session_collection, ticket_name])

            # Show that the rodsadmin's session collection is empty.
            out, err, ec = self.admin.run_icommand(['ils'])
            self.assertEqual(ec, 0);
            self.assertEqual(out.strip(), self.admin.session_collection + ':')
            self.assertEqual(len(err), 0)

            # Show that the rodsuser does not have any permissions on the rodsadmin's session collection.
            out, err, ec = self.admin.run_icommand(['ils', '-A'])
            self.assertEqual(ec, 0);
            self.assertNotIn(f'{self.user.username}#{self.user.zone_name}', out)
            self.assertEqual(len(err), 0)

            # Show that the rodsuser can use the ticket to create data objects in the rodsadmin's
            # session collection.
            for fname, fsize in [(filename + '_1', 100), (filename + '_2', 40 * 1024 * 1024)]:
                # Create a new data object as the rodsuser.
                test_file = os.path.join(self.user.local_session_dir, fname)
                lib.make_file(test_file, fsize, 'arbitrary')
                self.user.assert_icommand(['iput', '-t', ticket_name, test_file, self.admin.session_collection])

                # Show that a new data object exists in the rodsadmin's session collection.
                data_object = os.path.join(self.admin.session_collection, fname)
                _, out, _ = self.admin.assert_icommand(['ils', '-A', data_object], 'STDOUT', ['  ' + data_object])
                self.assertIn(f'{self.user.username}#{self.user.zone_name}:own', out)

        finally:
            for fname in [filename + '_1', filename + '_2']:
                self.admin.run_icommand(['ichmod', '-M', 'own', self.admin.username, fname])

            self.admin.run_icommand(['iticket', 'delete', ticket_name])

    def test_ticket_create_with_relative_paths_admin__issue_7103(self):
        collection_1, collection_1_ticket_name = 'admin_issue_7103_collection_1', 'admin_coll_1_ticket'
        collection_2, collection_2_ticket_name = 'admin_issue_7103_collection_2', 'admin_coll_2_ticket'
        data_object_1, data_object_1_ticket_name = 'admin_issue_7103_data_object_1', 'admin_object_1_ticket'
        data_object_2, data_object_2_ticket_name = 'admin_issue_7103_data_object_2', 'admin_object_2_ticket'
        home_data_object, home_data_object_ticket_name = 'admin_issue_7103_home_data_object', 'admin_home_object_ticket'

        home_collection_ticket_name = 'admin_home_coll_ticket'

        try:
            self.admin.assert_icommand(['icd'])

            # Create collections
            self.admin.assert_icommand(['imkdir', collection_1])
            self.admin.assert_icommand(['imkdir', collection_2])

            # Create objects
            self.admin.assert_icommand(['itouch', f'{collection_1}/{data_object_1}'])
            self.admin.assert_icommand(['itouch', f'{collection_2}/{data_object_2}'])
            self.admin.assert_icommand(['itouch', home_data_object])

            self.admin.assert_icommand(['icd', collection_1])

            # Create ticket for current working directory
            self.admin.assert_icommand(['iticket', 'create', 'read', '.', collection_1_ticket_name])
            self.admin.assert_icommand(['iticket', 'ls', collection_1_ticket_name], 'STDOUT', [collection_1_ticket_name])

            # Create ticket for object in current working directory
            self.admin.assert_icommand(['iticket', 'create', 'read', f'./{data_object_1}', data_object_1_ticket_name])
            self.admin.assert_icommand(['iticket', 'ls', data_object_1_ticket_name], 'STDOUT', [data_object_1_ticket_name])

            # Create ticket for parent directory
            self.admin.assert_icommand(['iticket', 'create', 'read', '../', home_collection_ticket_name])
            self.admin.assert_icommand(['iticket', 'ls', home_collection_ticket_name], 'STDOUT', [home_collection_ticket_name])

            # Create ticket for object in parent directory
            self.admin.assert_icommand(['iticket', 'create', 'read', f'../{home_data_object}', home_data_object_ticket_name])
            self.admin.assert_icommand(['iticket', 'ls', home_data_object_ticket_name], 'STDOUT', [home_data_object_ticket_name])

            # Create ticket for sibling directory
            self.admin.assert_icommand(['iticket', 'create', 'read', f'../{collection_2}', collection_2_ticket_name])
            self.admin.assert_icommand(['iticket', 'ls', collection_2_ticket_name], 'STDOUT', [collection_2_ticket_name])

            # Create ticket for object in sibling directory
            self.admin.assert_icommand(['iticket', 'create', 'read', f'../{collection_2}/{data_object_2}', data_object_2_ticket_name])
            self.admin.assert_icommand(['iticket', 'ls', data_object_2_ticket_name], 'STDOUT', [data_object_2_ticket_name])

        finally:
            # Cleanup
            self.admin.assert_icommand(['icd'])
            self.admin.assert_icommand(['irm', '-rf', collection_1])
            self.admin.assert_icommand(['irm', '-rf', collection_2])
            self.admin.assert_icommand(['irm', '-f', home_data_object])

            self.admin.run_icommand(['iticket', 'delete', collection_1_ticket_name])
            self.admin.run_icommand(['iticket', 'delete', collection_2_ticket_name])
            self.admin.run_icommand(['iticket', 'delete', data_object_1_ticket_name])
            self.admin.run_icommand(['iticket', 'delete', data_object_2_ticket_name])
            self.admin.run_icommand(['iticket', 'delete', home_collection_ticket_name])
            self.admin.run_icommand(['iticket', 'delete', home_data_object_ticket_name])

    def test_ticket_create_with_relative_paths_non_admin__issue_7103(self):
        collection_1, collection_1_ticket_name = 'user_issue_7103_collection_1', 'user_coll_1_ticket'
        collection_2, collection_2_ticket_name = 'user_issue_7103_collection_2', 'user_coll_2_ticket'
        data_object_1, data_object_1_ticket_name = 'user_issue_7103_data_object_1', 'user_object_1_ticket'
        data_object_2, data_object_2_ticket_name = 'user_issue_7103_data_object_2', 'user_object_2_ticket'
        home_data_object, home_data_object_ticket_name = 'user_issue_7103_home_data_object', 'user_home_object_ticket'

        home_collection_ticket_name = 'user_home_coll_ticket'

        try:
            self.user.assert_icommand(['icd'])

            # Create collections
            self.user.assert_icommand(['imkdir', collection_1])
            self.user.assert_icommand(['imkdir', collection_2])

            # Create objects
            self.user.assert_icommand(['itouch', f'{collection_1}/{data_object_1}'])
            self.user.assert_icommand(['itouch', f'{collection_2}/{data_object_2}'])
            self.user.assert_icommand(['itouch', home_data_object])

            self.user.assert_icommand(['icd', collection_1])

            # Create ticket for current working directory
            self.user.assert_icommand(['iticket', 'create', 'read', '.', collection_1_ticket_name])
            self.user.assert_icommand(['iticket', 'ls', collection_1_ticket_name], 'STDOUT', [collection_1_ticket_name])

            # Create ticket for object in current working directory
            self.user.assert_icommand(['iticket', 'create', 'read', f'./{data_object_1}', data_object_1_ticket_name])
            self.user.assert_icommand(['iticket', 'ls', data_object_1_ticket_name], 'STDOUT', [data_object_1_ticket_name])

            # Create ticket for parent directory
            self.user.assert_icommand(['iticket', 'create', 'read', '../', home_collection_ticket_name])
            self.user.assert_icommand(['iticket', 'ls', home_collection_ticket_name], 'STDOUT', [home_collection_ticket_name])

            # Create ticket for object in parent directory
            self.user.assert_icommand(['iticket', 'create', 'read', f'../{home_data_object}', home_data_object_ticket_name])
            self.user.assert_icommand(['iticket', 'ls', home_data_object_ticket_name], 'STDOUT', [home_data_object_ticket_name])

            # Create ticket for sibling directory
            self.user.assert_icommand(['iticket', 'create', 'read', f'../{collection_2}', collection_2_ticket_name])
            self.user.assert_icommand(['iticket', 'ls', collection_2_ticket_name], 'STDOUT', [collection_2_ticket_name])

            # Create ticket for object in sibling directory
            self.user.assert_icommand(['iticket', 'create', 'read', f'../{collection_2}/{data_object_2}', data_object_2_ticket_name])
            self.user.assert_icommand(['iticket', 'ls', data_object_2_ticket_name], 'STDOUT', [data_object_2_ticket_name])

        finally:
            # Cleanup
            self.user.assert_icommand(['icd'])
            self.user.assert_icommand(['irm', '-rf', collection_1])
            self.user.assert_icommand(['irm', '-rf', collection_2])
            self.user.assert_icommand(['irm', '-f', home_data_object])

            self.user.run_icommand(['iticket', 'delete', collection_1_ticket_name])
            self.user.run_icommand(['iticket', 'delete', collection_2_ticket_name])
            self.user.run_icommand(['iticket', 'delete', data_object_1_ticket_name])
            self.user.run_icommand(['iticket', 'delete', data_object_2_ticket_name])
            self.user.run_icommand(['iticket', 'delete', home_collection_ticket_name])
            self.user.run_icommand(['iticket', 'delete', home_data_object_ticket_name])

    def test_ticket_mtime_is_updated_when_ticket_properties_are_modified_by_admin__issue_7125(self):
        ticket_string = "issue_7125_ticket_admin"
        file_name = "issue_7125_file_admin"
        self.admin.assert_icommand(['itouch', file_name])

        self.admin.assert_icommand(['iticket', 'create', 'write', file_name, ticket_string])

        modify_ts, original_create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(modify_ts, original_create_ts)

        # Modify ticket usage amount
        time.sleep(1) # Must sleep between modifications to ensure modifications do not occur in the same second
        self.admin.assert_icommand(['iticket', 'mod', ticket_string, 'uses', '10'])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts) # Check that creation time is never updated
        self.assertGreater(modify_ts, create_ts) # Check that modification time is larger than the creation time
        self.assertGreater(modify_ts, previous_ts) # Check that the modification time is bigger than the previous modification time

        # Modify ticket expiration
        time.sleep(1)
        self.admin.assert_icommand(['iticket', 'mod', ticket_string, 'expire', '2104-05-07.17:22:00'])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Add ticket write-file amount restriction
        time.sleep(1)
        self.admin.assert_icommand(['iticket', 'mod', ticket_string, 'write-file', '10'])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Remove ticket write-file restriction
        time.sleep(1)
        self.admin.assert_icommand(['iticket', 'mod', ticket_string, 'write-file', '0'])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Add ticket write-bytes amount restriction
        time.sleep(1)
        self.admin.assert_icommand(['iticket', 'mod', ticket_string, 'write-bytes', '10'])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Remove ticket write-bytes restriction
        time.sleep(1)
        self.admin.assert_icommand(['iticket', 'mod', ticket_string, 'write-bytes', '0'])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Add ticket host restriction
        time.sleep(1)
        self.admin.assert_icommand(['iticket', 'mod', ticket_string, 'add', 'host', lib.get_hostname()])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Remove ticket host restriction
        time.sleep(1)
        self.admin.assert_icommand(['iticket', 'mod', ticket_string, 'remove', 'host', lib.get_hostname()])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Add ticket user restriction
        time.sleep(1)
        self.admin.assert_icommand(['iticket', 'mod', ticket_string, 'add', 'user', self.admin.username])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Remove ticket user restriction
        time.sleep(1)
        self.admin.assert_icommand(['iticket', 'mod', ticket_string, 'remove', 'user', self.admin.username])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Add ticket group restriction
        time.sleep(1)
        self.admin.assert_icommand(['iticket', 'mod', ticket_string, 'add', 'group', 'public'])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertGreater(modify_ts, previous_ts)

        # Remove ticket group restriction
        time.sleep(1)
        self.admin.assert_icommand(['iticket', 'mod', ticket_string, 'remove', 'group', 'public'])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

    def test_ticket_mtime_is_updated_when_ticket_properties_are_modified_by_non_admins__issue_7125(self):
        ticket_string = "issue_7125_ticket_non_admin"
        file_name = "issue_7125_file_non_admin"
        self.user.assert_icommand(['itouch', file_name])

        self.user.assert_icommand(['iticket', 'create', 'write', file_name, ticket_string])

        modify_ts, original_create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(modify_ts, original_create_ts)

        # Modify ticket usage amount
        time.sleep(1) # Must sleep between modifications to ensure modifications do not occur in the same second
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'uses', '10'])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts) # Check that creation time is never updated
        self.assertGreater(modify_ts, create_ts) # Check that modification time is larger than the creation time
        self.assertGreater(modify_ts, previous_ts) # Check that the modification time is bigger than the previous modification time

        # Modify ticket expiration
        time.sleep(1)
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'expire', '2104-05-07.17:22:00'])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Add ticket write-file amount restriction
        time.sleep(1)
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'write-file', '10'])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Remove ticket write-file restriction
        time.sleep(1)
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'write-file', '0'])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Add ticket write-bytes amount restriction
        time.sleep(1)
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'write-bytes', '10'])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Remove ticket write-bytes restriction
        time.sleep(1)
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'write-bytes', '0'])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Add ticket host restriction
        time.sleep(1)
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'add', 'host', lib.get_hostname()])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Remove ticket host restriction
        time.sleep(1)
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'remove', 'host', lib.get_hostname()])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Add ticket user restriction
        time.sleep(1)
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'add', 'user', self.user.username])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Remove ticket user restriction
        time.sleep(1)
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'remove', 'user', self.user.username])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

        # Add ticket group restriction
        time.sleep(1)
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'add', 'group', 'public'])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertGreater(modify_ts, previous_ts)

        # Remove ticket group restriction
        time.sleep(1)
        self.user.assert_icommand(['iticket', 'mod', ticket_string, 'remove', 'group', 'public'])
        previous_ts = modify_ts
        modify_ts, create_ts = get_modification_and_creation_time(self, ticket_string)
        self.assertEqual(original_create_ts, create_ts)
        self.assertGreater(modify_ts, create_ts)
        self.assertGreater(modify_ts, previous_ts)

    def test_exceeding_ticket_use_count_returns_correct_error_code__issue_7967_2720(self):
        ticket_string = "issue_7967_uses_count"
        data_object = "issue_7967_uses_filename"
        self.user.assert_icommand(['itouch', data_object])

        self.user.assert_icommand(['iticket', 'create', 'read', data_object, ticket_string])

        try:
            # Modify ticket usage amount.
            self.user.assert_icommand(['iticket', 'mod', ticket_string, 'uses', '3'])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 0', 'uses limit: 3'])
            self.user.assert_icommand(['iget', '-f', '-t', ticket_string, data_object])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 1'])
            self.user.assert_icommand(['iget', '-f', '-t', ticket_string, data_object])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 2'])
            self.user.assert_icommand(['iget', '-f', '-t', ticket_string, data_object])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 3'])
            self.user.assert_icommand(['iget', '-f', '-t', ticket_string, data_object], 'STDERR', ['-892000 CAT_TICKET_USES_EXCEEDED'])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 3'])

            # Increase ticket usage amount and show that the ticket can only be used the
            # expected number of times.
            with self.subTest('issue #2720 - use count only'):
                self.user.assert_icommand(['iticket', 'mod', ticket_string, 'uses', '5'])
                self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 3', 'uses limit: 5'])
                self.user.assert_icommand(['iget', '-f', '-t', ticket_string, data_object])
                self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 4'])
                self.user.assert_icommand(['iget', '-f', '-t', ticket_string, data_object])
                self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 5'])
                self.user.assert_icommand(['iget', '-f', '-t', ticket_string, data_object], 'STDERR', ['-892000 CAT_TICKET_USES_EXCEEDED'])
                self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 5'])

        finally:
            self.user.run_icommand(['iticket', 'delete', ticket_string])

    def test_exceeding_ticket_use_count_returns_correct_error_code_when_using_iput__issue_2720(self):
        data_object = 'issue_2720_uses_filename_using_iput'
        filename = f'{self.user.local_session_dir}/{data_object}'
        lib.make_file(filename, 10, 'arbitrary')
        self.user.assert_icommand(['iput', filename, data_object])

        ticket_string = 'issue_2720_uses_count_iput'
        self.user.assert_icommand(['iticket', 'create', 'write', data_object, ticket_string])

        try:
            # Modify ticket usage amount.
            self.user.assert_icommand(['iticket', 'mod', ticket_string, 'uses', '3'])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 0', 'uses limit: 3'])
            self.user.assert_icommand(['iput', '-f', '-t', ticket_string, filename, data_object])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 1'])
            self.user.assert_icommand(['iput', '-f', '-t', ticket_string, filename, data_object])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 2'])
            self.user.assert_icommand(['iput', '-f', '-t', ticket_string, filename, data_object])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 3'])
            self.user.assert_icommand(['iput', '-f', '-t', ticket_string, filename, data_object], 'STDERR', ['-892000 CAT_TICKET_USES_EXCEEDED'])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 3'])

            # Increase ticket usage amount and show that the ticket can only be used the
            # expected number of times.
            self.user.assert_icommand(['iticket', 'mod', ticket_string, 'uses', '5'])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 3', 'uses limit: 5'])
            self.user.assert_icommand(['iput', '-f', '-t', ticket_string, filename, data_object])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 4'])
            self.user.assert_icommand(['iput', '-f', '-t', ticket_string, filename, data_object])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 5'])
            self.user.assert_icommand(['iput', '-f', '-t', ticket_string, filename, data_object], 'STDERR', ['-892000 CAT_TICKET_USES_EXCEEDED'])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 5'])

            # Decrease the usage amount and show that the ticket still cannot be used to
            # write to the data object.
            self.user.assert_icommand(['iticket', 'mod', ticket_string, 'uses', '3'])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 5', 'uses limit: 3'])
            self.user.assert_icommand(['iput', '-f', '-t', ticket_string, filename, data_object], 'STDERR', ['-892000 CAT_TICKET_USES_EXCEEDED'])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['uses count: 5', 'uses limit: 3'])

        finally:
            self.user.run_icommand(['iticket', 'delete', ticket_string])

    def test_exceeding_ticket_write_file_count_returns_correct_error_code__issue_2720(self):
        data_object = 'issue_2720_write_file.txt'
        filename = f'{self.user.local_session_dir}/{data_object}'
        lib.make_file(filename, 10, 'arbitrary')
        self.user.assert_icommand(['iput', filename, data_object])

        ticket_string = 'issue_2720_write_file_count'
        self.user.assert_icommand(['iticket', 'create', 'write', data_object, ticket_string])

        try:
            # Modify ticket write-file amount.
            self.user.assert_icommand(['iticket', 'mod', ticket_string, 'write-file', '3'])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file count: 0', 'write file limit: 3'])
            self.user.assert_icommand(['iput', '-f', '-t', ticket_string, filename, data_object])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file count: 1'])
            self.user.assert_icommand(['iput', '-f', '-t', ticket_string, filename, data_object])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file count: 2'])
            self.user.assert_icommand(['iput', '-f', '-t', ticket_string, filename, data_object])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file count: 3'])
            self.user.assert_icommand(['iput', '-f', '-t', ticket_string, filename, data_object], 'STDERR', ['-896000 CAT_TICKET_WRITE_USES_EXCEEDED'])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file count: 3'])

            # Increase ticket write-file amount and show that the ticket can only be written to
            # the expected number of times.
            self.user.assert_icommand(['iticket', 'mod', ticket_string, 'write-file', '5'])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file count: 3', 'write file limit: 5'])
            self.user.assert_icommand(['iput', '-f', '-t', ticket_string, filename, data_object])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file count: 4'])
            self.user.assert_icommand(['iput', '-f', '-t', ticket_string, filename, data_object])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file count: 5'])
            self.user.assert_icommand(['iput', '-f', '-t', ticket_string, filename, data_object], 'STDERR', ['-896000 CAT_TICKET_WRITE_USES_EXCEEDED'])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file count: 5'])

            # Decrease the write-file amount and show that the ticket still cannot be used to
            # write to the data object.
            self.user.assert_icommand(['iticket', 'mod', ticket_string, 'write-file', '3'])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file count: 5', 'write file limit: 3'])
            self.user.assert_icommand(['iput', '-f', '-t', ticket_string, filename, data_object], 'STDERR', ['-896000 CAT_TICKET_WRITE_USES_EXCEEDED'])
            self.user.assert_icommand(['iticket', 'ls', ticket_string], 'STDOUT', ['write file count: 5', 'write file limit: 3'])

        finally:
            self.user.run_icommand(['iticket', 'delete', ticket_string])

    def test_iticket_prints_error_message_on_argument_overflow__issue_8975(self):
        # 20 arguments is the limit
        ec, _, _ = self.admin.assert_icommand(['iticket', *['potato'] * 21], 'STDERR', 'Too many command line arguments.')
        self.assertNotEqual(ec, 0)


def get_modification_and_creation_time(cls, ticket_string):
    out, err, ec = cls.admin.run_icommand(['iquest', '%s...%s', "select TICKET_MODIFY_TIME, TICKET_CREATE_TIME where TICKET_STRING = '{}'".format(ticket_string)])
    cls.assertEqual(ec, 0)
    cls.assertEqual(len(err), 0)

    out = out.strip().split('...')
    modification_time = out[0]
    creation_time = out[1]

    return int(modification_time), int(creation_time)

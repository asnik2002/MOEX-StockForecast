import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import MagicMock
from downloader.parallel import commit_pages
from downloader.engine import Queue
from downloader.parallel import defer, Deferred

class WriterTests(unittest.TestCase):
    def setUp(self):
        self.repo=MagicMock()
        self.conn=MagicMock()
        @contextmanager
        def connect():
            yield self.conn
        self.repo.connect=connect

    def page(self, ident, stamp, commit):
        return SimpleNamespace(task={"id":ident,"stamp":stamp},commit=commit,weight=1,fetch_seconds=0)

    def test_duplicate_page_committed_once(self):
        stamp=object()
        self.conn.execute.return_value.fetchone.return_value=("running",stamp)
        applied=[]
        p=self.page(1,stamp,lambda c:applied.append(1))
        self.assertEqual(commit_pages(self.repo,[p,p]),1)
        self.assertEqual(applied,[1])
        self.assertEqual(self.conn.execute.call_count,1)

    def test_stale_page_is_not_committed(self):
        self.conn.execute.return_value.fetchone.return_value=("pending",object())
        applied=[]
        p=self.page(1,object(),lambda c:applied.append(1))
        self.assertEqual(commit_pages(self.repo,[p]),0)
        self.assertEqual(applied,[])

    def test_changed_claim_stamp_is_not_committed(self):
        self.conn.execute.return_value.fetchone.return_value=("running","new-stamp")
        applied=[]
        p=self.page(1,"old-stamp",lambda c:applied.append(1))
        self.assertEqual(commit_pages(self.repo,[p]),0)
        self.assertEqual(applied,[])

    def test_distinct_current_pages_commit_in_one_connection(self):
        stamp1,stamp2=object(),object()
        self.conn.execute.return_value.fetchone.side_effect=[("running",stamp1),("running",stamp2)]
        applied=[]
        pages=[self.page(1,stamp1,lambda c:applied.append(1)),self.page(2,stamp2,lambda c:applied.append(2))]
        self.assertEqual(commit_pages(self.repo,pages),2)
        self.assertEqual(applied,[1,2])
        self.assertEqual(self.conn.execute.call_count,2)

    def test_sequential_current_claim_commits(self):
        q=Queue(self.repo)
        stamp=object()
        commit=MagicMock()
        q.prepare=MagicMock(return_value=(commit,1))
        self.conn.execute.return_value.fetchone.return_value=("running",stamp)
        q.step({"id":1,"stamp":stamp},None)
        commit.assert_called_once_with(self.conn)

    def test_sequential_stale_claim_skips_commit(self):
        q=Queue(self.repo)
        commit=MagicMock()
        q.prepare=MagicMock(return_value=(commit,1))
        self.conn.execute.return_value.fetchone.return_value=("running","new")
        q.step({"id":1,"stamp":"old"},None)
        commit.assert_not_called()

    def test_failure_update_uses_claim_stamp(self):
        q=Queue(self.repo)
        q.fail_in(self.conn,{"id":1,"stamp":"old","attempts":0},TimeoutError(),2)
        sql,params=self.conn.execute.call_args.args
        self.assertIn("AND updated_at=%s",sql)
        self.assertEqual(params[-2:],(1,"old"))

    def test_deferred_update_uses_claim_stamp(self):
        defer(Queue(self.repo),self.conn,{"id":2,"stamp":"old"},Deferred("cooldown",429,5),0)
        sql,params=self.conn.execute.call_args.args
        self.assertIn("AND updated_at=%s",sql)
        self.assertEqual(params[-2:],(2,"old"))

if __name__=="__main__":unittest.main()

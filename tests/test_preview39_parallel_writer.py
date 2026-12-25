import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import MagicMock
from downloader.parallel import commit_pages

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

if __name__=="__main__":unittest.main()

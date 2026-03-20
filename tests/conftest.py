"""Shared test fixtures."""
import pytest


@pytest.fixture
def fake_post():
    """Factory for a minimal fake PRAW submission-like object."""
    class FakeComment:
        def __init__(self, body):
            self.body = body

    class FakeCommentForest(list):
        def replace_more(self, limit=0):
            pass

    class FakePost:
        def __init__(self, id, title, selftext="", score=10, permalink="/r/smallbusiness/comments/abc/"):
            self.id = id
            self.title = title
            self.selftext = selftext
            self.score = score
            self.permalink = permalink
            self.comments = FakeCommentForest()

        def add_comment(self, body):
            self.comments.append(FakeComment(body))

    return FakePost

"""The mock hub's review rounds and questions follow InteropHub's API contract
(Sections 5.1, 5.2, 5.4, 11, and 12) closely enough for the browser checks."""

import unittest

import mock_hub
import test_mock_hub

DOCUMENT = "/api/guide/example-core-document"


class MockReviewTest(unittest.TestCase):
    # The server and request helper of the comments tests, without their tests.
    setUpClass = classmethod(test_mock_hub.MockHubTest.setUpClass.__func__)
    tearDownClass = classmethod(test_mock_hub.MockHubTest.tearDownClass.__func__)
    request = test_mock_hub.MockHubTest.request

    def setUp(self):
        state = self.server.state
        state.rounds.clear(); state.questions.clear(); state.comments.clear()
        state.features = list(mock_hub.FEATURES)
        self.round, self.questions = mock_hub.seed_review(state)
        self.reader = "ihg_review_reader"; self.other = "ihg_review_other"; self.author = "ihg_review_author"; self.visitor = "ihg_review_visitor"
        state.tokens[self.reader] = {"user": mock_hub.READER, "isAuthor": False}
        state.tokens[self.other] = {"user": mock_hub.OTHER, "isAuthor": False}
        state.tokens[self.author] = {"user": mock_hub.AUTHOR, "isAuthor": True}
        state.tokens[self.visitor] = {"user": {"userId": 12, "displayName": "Pat Visitor", "organization": None}, "isAuthor": False}

    def review(self, token):
        status, _, body = self.request(DOCUMENT + "/review", token=token)
        self.assertEqual(200, status); return body["review"]

    def answer(self, token, question, body, method="POST"):
        path = "%s/review/%d/questions/%d/answer" % (DOCUMENT, self.round["roundId"], question["questionId"])
        return self.request(path, method, body, token=token)

    def summary(self, token, text):
        return self.request("%s/review/%d/summary" % (DOCUMENT, self.round["roundId"]), "POST", {"text": text}, token=token)

    def test_features_and_older_hubs(self):
        status, _, info = self.request(DOCUMENT, token=self.reader)
        self.assertEqual(["document-anchor", "review-rounds", "review-questions"], info["features"])
        self.server.state.features = None
        status, _, info = self.request(DOCUMENT, token=self.reader)
        self.assertNotIn("features", info)
        status, _, body = self.request(DOCUMENT + "/review", token=self.reader)
        self.assertEqual((404, "not_found"), (status, body["error"]))
        status, _, body = self.request(DOCUMENT + "/comments", "POST", {"anchor": "_document", "text": "Whole"}, token=self.reader)
        self.assertEqual((400, "anchor"), (status, body["field"]))

    def test_review_for_reviewers_only(self):
        review = self.review(self.reader)
        self.assertEqual(("INVITED", 0, 2, 0), (review["status"], review["commentCount"], review["questions"]["required"], review["questions"]["requiredAnswered"]))
        self.assertEqual([self.questions[0]["questionId"], self.questions[1]["questionId"]], review["missingRequiredQuestionIds"])
        self.assertIsNone(self.review(self.visitor))
        self.assertIsNone(self.review(self.author))

    def test_summary_then_answers_complete_the_review(self):
        status, _, thread = self.summary(self.reader, "Overall, fine.")
        self.assertEqual(201, status)
        self.assertEqual(("_document", None, None, True, 1), (thread["anchor"], thread["blockIndex"], thread["snippet"], thread["isReviewSummary"], thread["reviewRoundNumber"]))
        self.assertEqual("STARTED", self.review(self.reader)["status"])
        status, _, again = self.summary(self.reader, "Overall, fine. Edited.")
        self.assertEqual((200, thread["id"]), (status, again["id"]))
        status, _, question = self.answer(self.reader, self.questions[0], {"choices": ["yes"]})
        self.assertEqual(200, status)
        self.assertTrue(question["answersVisible"]); self.assertEqual(2, question["tally"]["answered"]); self.assertIsNone(question["notAnsweredBy"])
        self.answer(self.reader, self.questions[1], {"choices": ["a"], "note": "Until the call."})
        review = self.review(self.reader)
        self.assertEqual(("COMPLETE", []), (review["status"], review["missingRequiredQuestionIds"]))
        status, _, _ = self.answer(self.reader, self.questions[1], None, "DELETE")
        self.assertEqual(204, status)
        self.assertEqual("STARTED", self.review(self.reader)["status"])

    def test_answers_are_checked_against_the_type(self):
        cases = [
            (self.questions[0], {"choices": ["yes", "no"]}, "choices"),
            (self.questions[1], {"choices": ["other"]}, "otherText"),
            (self.questions[1], {"choices": ["a"], "otherText": "x"}, "otherText"),
            (self.questions[2], {"choices": ["a", "a"]}, "choices"),
            (self.questions[3], {"text": "one\ntwo"}, "text"),
            (self.questions[4], {"choices": ["a"]}, "choices"),
            (self.questions[0], {"choices": ["yes"], "note": "n" * 501}, "note"),
        ]
        for question, body, field in cases:
            status, _, error = self.answer(self.reader, question, body)
            self.assertEqual((400, field), (status, error.get("field")), body)
        status, _, _ = self.answer(self.reader, self.questions[2], {"choices": []})
        self.assertEqual(200, status, "An empty choose-any answer is an answer.")
        status, _, error = self.answer(self.reader, self.questions[5], {"choices": ["yes"]})
        self.assertEqual(409, status, "A resolved question took an answer.")
        status, _, error = self.answer(self.visitor, self.questions[0], {"choices": ["yes"]})
        self.assertEqual(403, status)

    def test_question_visibility(self):
        path = "%s/review/%d/questions" % (DOCUMENT, self.round["roundId"])
        status, _, body = self.request(path, token=self.reader)
        listed = {q["text"]: q for q in body["questions"]}
        self.assertEqual(6, len(listed), "A reviewer saw a withdrawn question.")
        self.assertFalse(listed[self.questions[0]["text"]]["answersVisible"])
        self.assertIsNone(listed[self.questions[0]["text"]]["tally"])
        status, _, body = self.request(path, token=self.author)
        self.assertEqual(7, len(body["questions"]))
        first = body["questions"][0]
        self.assertTrue(first["answersVisible"]); self.assertEqual(["Test Reader"], [u["displayName"] for u in first["notAnsweredBy"]])
        status, _, _ = self.request(path, token=self.visitor)
        self.assertEqual(403, status)

    def test_responses_and_comments_accept(self):
        path = "%s/review/%d/response" % (DOCUMENT, self.round["roundId"])
        status, _, body = self.request(path, "POST", {"response": "opt_out_future"}, token=self.reader)
        self.assertEqual(("NOT_THIS_ROUND", True), (body["review"]["status"], body["review"]["optedOutOfFuture"]))
        status, _, body = self.request(path, "POST", {"response": "maybe"}, token=self.reader)
        self.assertEqual((400, "response"), (status, body["field"]))
        self.request(path, "POST", {"response": "accept"}, token=self.reader)
        self.assertEqual(("NOT_STARTED", False), (self.review(self.reader)["status"], self.review(self.reader)["optedOutOfFuture"]))
        status, _, thread = self.request(DOCUMENT + "/comments", "POST", {"anchor": "_document", "text": "Whole"}, token=self.reader)
        self.assertEqual((201, False), (status, thread["isReviewSummary"]))
        review = self.review(self.reader)
        self.assertEqual(("STARTED", 1), (review["status"], review["commentCount"]))
        status, _, body = self.request(DOCUMENT + "/comments", "POST", {"anchor": "_document", "blockIndex": 0, "text": "Whole"}, token=self.reader)
        self.assertEqual((400, "blockIndex"), (status, body["field"]))


if __name__ == "__main__":
    unittest.main()

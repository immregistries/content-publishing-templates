"""Headless browser check for review rounds and review questions (stdlib only).

Serves the guide built in InteropHub comment mode (--root) against the mock
hub, seeded with the demo comments (mock_hub.seed_demo) and an open review
round with a question of each type (mock_hub.seed_review). The round reviews
the label main (output/guide/). It checks, as reviewers, the topic team, and a
reader who is neither:

- the banner: open, past due, complete, stepped out, another label, the
  questions count, collapsing it (remembered), and the strip's dot;
- "Your review" in the Review tab: status, focus, required questions with
  links, finishing with a required question unanswered, finishing, and
  editing the overall comment;
- step-out links with in-page confirmation and undo, and "I'll review";
- whole-document comments and the Overall group in the Comments tab;
- questions: markers beside their blocks, each answer type with and without
  Other, others' answers hidden until answering, change and clear, drafts,
  resolved and withdrawn questions, and the topic team's read-only view;
- a hub without review-questions, without document-anchor, and without
  review rounds at all (GET .../review answers 404).
"""

import argparse
import base64
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.request

import mock_hub
from browser_check import HELPERS, Quiet, QuietServer, WebSocket, check, evaluate, wait_for

SITE = "http://127.0.0.1:8765"
STATIC = SITE + "/output/guide/"
RELEASE = SITE + "/output/release/"
WIDE = (1400, 1000)
VISITOR = {"userId": 12, "displayName": "Pat Visitor", "organization": "Example Organization"}

REVIEW_HELPERS = """
window.banner = function () { return document.getElementById('guide-review-banner'); };
window.bannerText = function () { var b = banner(); return b ? b.textContent : ''; };
window.yr = function () { return document.getElementById('guide-your-review'); };
window.Q = function (text) {
  return Array.from(document.querySelectorAll('#guide-list-review .guide-question-card'))
    .find(function (c) { return c.querySelector('.guide-question-text').textContent === text; });
};
window.btn = function (node, label) {
  return node && Array.from(node.querySelectorAll('button')).find(function (b) { return b.textContent === label; });
};
window.marker = function (text) {
  return Array.from(document.querySelectorAll('.guide-question-marker')).find(function (m) { return m.querySelector('.guide-question-badge').title === text; });
};
window.typeInto = function (node, value) { node.value = value; node.dispatchEvent(new Event('input', {bubbles: true})); return true; };
window.pick = function (card, key) { card.querySelector('.guide-answer-form input[value="' + key + '"]').click(); return true; };
window.submitAnswer = function (card) { card.querySelector('.guide-answer-form').requestSubmit(); return true; };
window.overallGroup = function () { return document.querySelector('#guide-list-comments .guide-annotation-group--overall'); };
true
"""

Q1 = "Is the second paragraph clear enough to keep?"
Q2 = "Which status should this row have?"
Q3 = "Which programs does this affect?"
Q4 = "What one thing would you change?"
Q5 = "What is missing from this section?"
Q6 = "Should the introduction name the fixture?"
Q7 = "A question the author withdrew"


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--browser", required=True); parser.add_argument("--root", required=True)
    parser.add_argument("--screenshots", help="Folder to save pictures of the review features for a visual check.")
    args = parser.parse_args()
    if args.screenshots: os.makedirs(args.screenshots, exist_ok=True)
    guide = os.path.join(args.root, "output", "guide", "index.html")
    folder = os.path.join(args.root, "output", "release"); os.makedirs(folder, exist_ok=True)
    shutil.copyfile(guide, os.path.join(folder, "index.html"))

    static = QuietServer(("127.0.0.1", 8765), lambda *values, **kw: Quiet(*values, directory=args.root, **kw))
    hub = mock_hub.serve(8766, [SITE])
    mock_hub.seed_demo(hub.state, SITE)
    rnd, questions = mock_hub.seed_review(hub.state, SITE)
    for server in (static, hub): threading.Thread(target=server.serve_forever, daemon=True).start()
    profiles = []; processes = []

    def load(ws, url, ready):
        evaluate(ws, "location.href = %s; true" % json.dumps(url))
        time.sleep(.3)
        wait_for(ws, "document.readyState === 'complete' && document.body.className.includes('guide-lens-')", 20)
        evaluate(ws, HELPERS); evaluate(ws, REVIEW_HELPERS)
        if ready: wait_for(ws, ready, 15)

    def signed_in(user):
        return "document.getElementById('guide-comments-status').textContent.includes('Signed in as %s') && T('position') !== undefined" % user["displayName"]

    def open_profile(token, user, author=False, page=STATIC, ready=None):
        profile = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); profiles.append(profile)
        command = [args.browser, "--headless", "--disable-gpu", "--no-sandbox", "--no-first-run", "--remote-allow-origins=*", "--remote-debugging-port=0", "--user-data-dir=" + profile.name, "about:blank"]
        processes.append(subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        active = os.path.join(profile.name, "DevToolsActivePort"); end = time.time() + 30
        while True:
            try:
                with open(active, encoding="utf-8") as handle: port = int(handle.readline().strip())
                request = urllib.request.Request("http://127.0.0.1:%d/json/new?%s" % (port, STATIC), method="PUT")
                with urllib.request.urlopen(request) as response: target = json.load(response)
                break
            except (OSError, ValueError):
                if time.time() > end: raise
                time.sleep(.2)
        ws = WebSocket(target["webSocketDebuggerUrl"])
        ws.send("Emulation.setDeviceMetricsOverride", {"width": WIDE[0], "height": WIDE[1], "deviceScaleFactor": 1, "mobile": False})
        wait_for(ws, "location.hostname === '127.0.0.1' && location.port === '8765'", 30)
        hub.state.tokens[token] = {"user": user, "isAuthor": author}
        key = "content-guide-token:http://127.0.0.1:8766:example-core-document"
        value = json.dumps({"accessToken": token, "expiresAt": "2099-01-01T00:00:00.000Z", "user": user})
        evaluate(ws, "localStorage.setItem(%s, %s); true" % (json.dumps(key), json.dumps(value)))
        load(ws, page, ready or signed_in(user))
        return ws

    def screenshot(ws, name, scroll=None):
        if not args.screenshots: return
        evaluate(ws, scroll or "window.scrollTo(0, 0); true")
        time.sleep(.6)
        shot = ws.send("Page.captureScreenshot", {"format": "png"})
        with open(os.path.join(args.screenshots, name + ".png"), "wb") as handle: handle.write(base64.b64decode(shot["result"]["data"]))

    def month_of(ws, iso):
        return evaluate(ws, "new Intl.DateTimeFormat(undefined, {month: 'long'}).format(new Date(%s))" % json.dumps(iso))

    try:
        # ---- A reviewer who must confirm, on the round's label ----
        reader = open_profile("ihg_review_reader", mock_hub.READER, ready=signed_in(mock_hub.READER) + " && banner() !== null && document.querySelectorAll('.guide-question-marker').length === 4")
        month = month_of(reader, rnd["closesAt"])
        check(reader, "bannerText().includes(\"You're a reviewer for Round 1 (main). Please review by\") && bannerText().includes(%s) && bannerText().includes('Your status: Invited, 0 comments, 0 of 2 required questions answered.') && bannerText().includes('Focus: Check the detail section.') && !bannerText().includes('This round is reviewing')" % json.dumps(month),
              "The open banner did not show the round, deadline, status, questions, and focus.", "bannerText()")
        check(reader, "var b=banner(), h=document.querySelector('.guide-header'), s=document.querySelector('.guide-status-banner'); h.nextElementSibling === b && (b.compareDocumentPosition(s) & Node.DOCUMENT_POSITION_FOLLOWING)",
              "The banner is not below the header and above the status notice.")
        check(reader, "strip('review').querySelector('.guide-lens-due') !== null", "The strip's Review count had no dot while the review was open.")
        check(reader, "btn(banner(), \"I'll review\") && btn(banner(), 'Finish my review') && btn(banner(), 'Not able to review this time')",
              "The Invited banner lacked I'll review, Finish my review, or the step-out link.")

        # Markers beside their blocks: a block, a row, a section heading. None
        # for the whole-document, resolved, or withdrawn questions. Hidden
        # until the Review lens is on.
        check(reader, "!shown('.guide-question-marker')", "Question markers showed with the panel closed.")
        check(reader, "var m=marker(%s); m && m.nextElementSibling.matches('p[data-anchor=\"fixture-introduction\"][data-block-index=\"1\"]')" % json.dumps(Q1),
              "A question's marker was not beside its block.")
        check(reader, "var m=marker(%s); m && m.closest('tr#fx-1') && m.classList.contains('guide-question-marker--row')" % json.dumps(Q2),
              "A row question's marker was not in its row.")
        check(reader, "var m=marker(%s); m && /^H[1-6]$/.test(m.previousElementSibling.tagName) && m.closest('section#detail')" % json.dumps(Q5),
              "A section question's marker was not under its heading.")
        check(reader, "!marker(%s) && !marker(%s) && !marker(%s)" % (json.dumps(Q4), json.dumps(Q6), json.dumps(Q7)),
              "The whole-document, resolved, or withdrawn question had a marker.")

        screenshot(reader, "review-1-banner-invited")
        evaluate(reader, "btn(banner(), \"I'll review\").click(); true")
        wait_for(reader, "bannerText().includes('Your status: Not started, 0 comments')")

        # ---- The Review tab ----
        evaluate(reader, "strip('review').click(); true")
        check(reader, "shown('.guide-question-marker') && yr() && document.getElementById('guide-tabpanel-review').firstElementChild === yr()",
              "The Review lens did not show markers, or Your review is not at the top of the tab.")
        check(reader, "yr().textContent.includes('Round 1 (main) · Not started · 0 comments') && yr().textContent.includes('0 of 2 required questions answered.') && yr().querySelectorAll(':scope > .guide-missing-questions .guide-missing-questions__link').length === 2 && yr().textContent.includes('goes directly to Test Author, the author for this round.')",
              "Your review did not show the status, required questions, or the round author.", "yr().textContent")
        check(reader, "var g=document.querySelector('#guide-list-review .guide-annotation-group'); g.classList.contains('guide-annotation-group--overall') && g.textContent.includes(%s)" % json.dumps(Q4),
              "The whole-document question was not first in the Review tab.")
        check(reader, "Q(%s) && Q(%s) && Q(%s) && Q(%s) && !Q(%s) && !Q(%s) && count('review') === '8'" % tuple(json.dumps(q) for q in (Q1, Q2, Q3, Q5, Q6, Q7)),
              "The Review tab did not list the open questions only, or counted them wrong.", "count('review')")
        check(reader, "Q(%s).textContent.includes('Answer to see how others answered.') && !Q(%s).querySelector('.guide-question-answers') && Q(%s).textContent.includes('Required') && Q(%s).textContent.includes('Not answered')" % ((json.dumps(Q1),) * 4),
              "Others' answers showed before the reader answered.")
        evaluate(reader, "document.querySelector('[data-guide-filter=review-state] [data-value=all]').click(); true")
        wait_for(reader, "Q(%s) !== undefined" % json.dumps(Q6))
        check(reader, "Q(%s).textContent.includes('Resolved: Decided: yes, in the next version.') && Q(%s).textContent.includes('Resolved') && !Q(%s).querySelector('.guide-answer-form') && !Q(%s)" % (json.dumps(Q6), json.dumps(Q6), json.dumps(Q6), json.dumps(Q7)),
              "A resolved question did not show its note, took answers, or a withdrawn question showed.")
        evaluate(reader, "document.querySelector('[data-guide-filter=review-state] [data-value=open]').click(); true")

        screenshot(reader, "review-2-review-tab", "document.getElementById('fixture-introduction').scrollIntoView(); true")
        # A marker opens its question in the Review tab.
        evaluate(reader, "strip('comments').click(); marker(%s) ? true : true" % json.dumps(Q1))
        evaluate(reader, "strip('review').click(); marker(%s).querySelector('button').click(); true" % json.dumps(Q1))
        wait_for(reader, "lensIs('review') && Q(%s).closest('.guide-annotation-item').classList.contains('guide-highlight')" % json.dumps(Q1))

        # A comment moves the reader to Started.
        evaluate(reader, "document.querySelector('p[data-anchor=\"review-item\"] > .guide-comment-button').click(); true")
        wait_for(reader, "document.querySelector('p[data-anchor=\"review-item\"] > .guide-comment-form textarea') !== null")
        evaluate(reader, "var f=document.querySelector('p[data-anchor=\"review-item\"] > .guide-comment-form'); f.querySelector('textarea').value='A reviewer comment'; var c=f.querySelector('input[type=checkbox]'); if (c) c.click(); f.requestSubmit(); true")
        wait_for(reader, "bannerText().includes('Your status: Started, 1 comment,')")

        # ---- Finishing with required questions unanswered ----
        evaluate(reader, "btn(banner(), 'Finish my review').click(); true")
        wait_for(reader, "lensIs('review') && document.activeElement && document.activeElement.closest('.guide-your-review__finish')")
        check(reader, "yr().querySelector('.guide-your-review__finish').textContent.includes('To finish, also answer the required questions:') && yr().querySelector('.guide-your-review__finish').textContent.includes(%s)" % json.dumps(Q2),
              "The finish form did not name the unanswered required questions.")
        evaluate(reader, "var f=yr().querySelector('.guide-comment-form'); typeInto(f.querySelector('textarea'), 'Reads well overall.'); var c=f.querySelector('input[type=checkbox]'); if (c && !c.checked) c.click(); f.requestSubmit(); true")
        wait_for(reader, "yr().textContent.includes('Your overall comment is saved. To finish, answer:') && yr().querySelector('.guide-your-review__summary') && yr().querySelector('.guide-your-review__summary').textContent === 'Reads well overall.'")
        check(reader, "bannerText().includes('Your status: Started') && strip('review').querySelector('.guide-lens-due')",
              "Finishing with required questions unanswered did not leave the reader Started.", "bannerText()")
        summary = next(c for c in hub.state.comments.values() if c.get("reviewRoundId") == rnd["roundId"])
        assert summary["anchor"] == "_document" and summary["text"] == "Reads well overall.", "The overall comment was not saved as a review summary."

        # ---- Answering: yes/no with a note; choose one with Other ----
        evaluate(reader, "pick(Q(%s), 'yes'); typeInto(Q(%s).querySelector('.guide-answer-note'), 'Short and clear.'); submitAnswer(Q(%s)); true" % ((json.dumps(Q1),) * 3))
        wait_for(reader, "Q(%s).querySelector('.guide-my-answer') && Q(%s).querySelector('.guide-question-answers')" % (json.dumps(Q1), json.dumps(Q1)))
        check(reader, "var c=Q(%s); c.textContent.includes('Your answer: Yes') && c.textContent.includes('Note: Short and clear.') && c.textContent.includes('Dana Reviewer, Example State IIS: Yes') && c.querySelector('.guide-question-tally').textContent.includes('Yes2') && c.textContent.includes('Answered')" % json.dumps(Q1),
              "After answering, the reader did not see their answer, others' answers, and the tally.", "Q(%s).textContent" % json.dumps(Q1))
        wait_for(reader, "yr().textContent.includes('1 of 2 required questions answered.') && yr().querySelectorAll('.guide-missing-questions__link').length >= 1")
        evaluate(reader, "pick(Q(%s), 'other'); true" % json.dumps(Q2))
        check(reader, "!Q(%s).querySelector('.guide-answer-other').hidden" % json.dumps(Q2), "Choosing Other did not open its text box.")
        evaluate(reader, "submitAnswer(Q(%s)); true" % json.dumps(Q2))
        wait_for(reader, "Q(%s).querySelector('.guide-form-error').textContent === 'Say what your Other answer is.'" % json.dumps(Q2))
        evaluate(reader, "typeInto(Q(%s).querySelector('.guide-answer-other'), 'Under discussion'); submitAnswer(Q(%s)); true" % (json.dumps(Q2), json.dumps(Q2)))
        wait_for(reader, "Q(%s).textContent.includes('Your answer: Other: Under discussion') && Q(%s).querySelector('.guide-question-tally').textContent.includes('Other2')" % (json.dumps(Q2), json.dumps(Q2)))

        screenshot(reader, "review-3-answered", "Q(%s).scrollIntoView(); true" % json.dumps(Q1))
        # The last required answer completes the review.
        wait_for(reader, "bannerText().includes('Thank you. Your review of Round 1 is complete.') && !strip('review').querySelector('.guide-lens-due') && btn(banner(), 'Edit my overall comment')")
        check(reader, "!yr().textContent.includes('To finish') && yr().textContent.includes('2 of 2 required questions answered.')",
              "Your review still asked for answers after the review was complete.", "yr().textContent")

        # ---- Choose any with Other, short text, long text with a draft ----
        evaluate(reader, "pick(Q(%s), 'a'); pick(Q(%s), 'c'); pick(Q(%s), 'other'); typeInto(Q(%s).querySelector('.guide-answer-other'), 'Schools'); submitAnswer(Q(%s)); true" % ((json.dumps(Q3),) * 5))
        wait_for(reader, "Q(%s).textContent.includes('Your answer: Childhood; Travel; Other: Schools')" % json.dumps(Q3))
        evaluate(reader, "typeInto(Q(%s).querySelector('.guide-answer-form input[name=text]'), 'Name the 2.5.1 profile'); submitAnswer(Q(%s)); true" % (json.dumps(Q4), json.dumps(Q4)))
        wait_for(reader, "Q(%s).textContent.includes('Your answer: Name the 2.5.1 profile')" % json.dumps(Q4))
        evaluate(reader, "typeInto(Q(%s).querySelector('.guide-answer-form textarea'), 'A worked example.\\nAnd a diagram.'); true" % json.dumps(Q5))
        load(reader, STATIC + "?lens=review", "Q(%s) !== undefined" % json.dumps(Q5))
        check(reader, "Q(%s).querySelector('.guide-form-draft') && Q(%s).querySelector('.guide-answer-form textarea').value === 'A worked example.\\nAnd a diagram.'" % (json.dumps(Q5), json.dumps(Q5)),
              "An unsaved answer was not restored after a reload.")
        evaluate(reader, "submitAnswer(Q(%s)); true" % json.dumps(Q5))
        wait_for(reader, "Q(%s).textContent.includes('Your answer: A worked example.')" % json.dumps(Q5))
        check(reader, "!Object.keys(localStorage).some(k => k.startsWith('content-guide-draft:') && k.endsWith(':answer:%d'))" % questions[4]["questionId"],
              "A saved answer's draft was not cleared.")

        # Change one answer and clear another.
        evaluate(reader, "btn(Q(%s), 'Change').click(); true" % json.dumps(Q1))
        wait_for(reader, "Q(%s).querySelector('.guide-answer-form input[value=no]') !== null" % json.dumps(Q1))
        evaluate(reader, "pick(Q(%s), 'no'); submitAnswer(Q(%s)); true" % (json.dumps(Q1), json.dumps(Q1)))
        wait_for(reader, "Q(%s).textContent.includes('Your answer: No') && Q(%s).querySelector('.guide-question-tally').textContent.includes('Yes1') && Q(%s).querySelector('.guide-question-tally').textContent.includes('No1')" % ((json.dumps(Q1),) * 3))
        evaluate(reader, "btn(Q(%s), 'Clear').click(); true" % json.dumps(Q3))
        wait_for(reader, "Q(%s).querySelector('.guide-answer-form') && !Q(%s).querySelector('.guide-my-answer')" % (json.dumps(Q3), json.dumps(Q3)))
        assert mock_hub.READER["userId"] not in questions[2]["answers"], "Clearing an answer did not delete it."

        # ---- Editing the overall comment ----
        evaluate(reader, "btn(banner(), 'Edit my overall comment').click(); true")
        wait_for(reader, "yr().querySelector('.guide-your-review__finish textarea') && yr().querySelector('.guide-your-review__finish textarea').value === 'Reads well overall.'")
        evaluate(reader, "var f=yr().querySelector('.guide-comment-form'); typeInto(f.querySelector('textarea'), 'Reads well overall. One small point on 4.2.'); f.requestSubmit(); true")
        wait_for(reader, "yr().querySelector('.guide-your-review__summary') && yr().querySelector('.guide-your-review__summary').textContent === 'Reads well overall. One small point on 4.2.'")
        assert summary["text"] == "Reads well overall. One small point on 4.2." and summary["editedAt"], "Editing the overall comment did not replace it."
        assert len([c for c in hub.state.comments.values() if c.get("reviewRoundId")]) == 1, "Editing the overall comment made a second one."

        # ---- Whole-document comments and the Overall group ----
        evaluate(reader, "strip('comments').click(); true")
        check(reader, "var b=document.querySelector('#guide-whole-document button'); b && b.textContent === 'Comment on the whole document' && b.closest('#guide-tabpanel-comments')",
              "The Comments tab had no whole-document button.")
        evaluate(reader, "document.querySelector('#guide-whole-document button').click(); true")
        wait_for(reader, "document.querySelector('#guide-whole-document .guide-comment-form textarea') !== null")
        evaluate(reader, "var f=document.querySelector('#guide-whole-document .guide-comment-form'); typeInto(f.querySelector('textarea'), 'The whole guide needs a glossary.'); var c=f.querySelector('input[type=checkbox]'); if (c) c.click(); f.requestSubmit(); true")
        wait_for(reader, "T('The whole guide needs a glossary.') !== undefined")
        check(reader, "var g=document.querySelector('#guide-list-comments .guide-annotation-group'); g === overallGroup() && g.querySelector('.guide-annotation-group__title').textContent.startsWith('Overall') && g.contains(T('The whole guide needs a glossary.')) && g.contains(T('Reads well overall.')) && T('Reads well overall.').querySelector('.guide-summary-badge').textContent === 'Overall review, Round 1' && !T('The whole guide needs a glossary.').querySelector('.guide-summary-badge') && !document.querySelector('.guide-annotation-group--unplaced').contains(T('The whole guide needs a glossary.'))",
              "Whole-document comments and the overall review were not listed first under Overall, with the badge.")
        check(reader, "hubThread('The whole guide needs a glossary.').anchor === '_document' && hubThread('The whole guide needs a glossary.').blockIndex === null && hubThread('The whole guide needs a glossary.').snippet === null",
              "A whole-document comment was not saved on _document without a block or snippet.")
        screenshot(reader, "review-4-overall-group")
        evaluate(reader, "document.querySelector('[data-guide-filter=mine]').click(); true")
        check(reader, "overallGroup() && overallGroup().contains(T('Reads well overall.'))", "Mine left out the reader's overall review.")
        evaluate(reader, "document.querySelector('[data-guide-filter=mine]').click(); true")

        # ---- A second reviewer: step out and undo, collapse, past due, another label ----
        other = open_profile("ihg_review_other", mock_hub.OTHER, ready=signed_in(mock_hub.OTHER) + " && banner() !== null")
        check(other, "bannerText().includes('Your status: Started, 0 comments, 2 of 2 required questions answered.')",
              "An answer alone did not make a reviewer Started.", "bannerText()")
        evaluate(other, "btn(banner(), 'Not able to review this time').click(); true")
        wait_for(other, "banner().querySelector('.guide-confirmation') !== null")
        evaluate(other, "btn(banner().querySelector('.guide-confirmation'), 'Not able to review this time').click(); true")
        wait_for(other, "bannerText().includes('Thanks for letting us know.') && bannerText().includes(\"You're not counted as a reviewer for Round 1.\") && banner().dataset.state === 'stepped-out' && !strip('review').querySelector('.guide-lens-due')")
        evaluate(other, "btn(banner(), 'Undo').click(); true")
        wait_for(other, "bannerText().includes('Your status: Started')")
        evaluate(other, "btn(banner(), 'Remove me from future review rounds').click(); true")
        wait_for(other, "banner().querySelector('.guide-confirmation') !== null")
        evaluate(other, "btn(banner().querySelector('.guide-confirmation'), 'Remove me from future rounds').click(); true")
        wait_for(other, "bannerText().includes(\"You won't be asked to review this topic again.\")")
        assert rnd["members"][mock_hub.OTHER["userId"]]["optedOut"], "Removing oneself from future rounds was not recorded."
        evaluate(other, "strip('review').click(); true")
        check(other, "yr().textContent.includes('You stepped out of this round and of future review rounds for this topic.') && btn(yr(), 'Undo') && !yr().querySelector('.guide-comment-form')",
              "Your review did not say the reviewer stepped out, or still offered the finish form.")
        evaluate(other, "btn(yr(), 'Undo').click(); true")
        wait_for(other, "bannerText().includes('Your status: Started') && yr().querySelector('.guide-comment-form') !== null")
        assert not rnd["members"][mock_hub.OTHER["userId"]]["optedOut"], "Undo did not clear the step-out."

        evaluate(other, "document.querySelector('.guide-review-banner__toggle').click(); true")
        wait_for(other, "banner().classList.contains('guide-review-banner--collapsed') && bannerText().includes('Your review of Round 1 (main): Started.')")
        load(other, STATIC, "banner() !== null")
        check(other, "banner().classList.contains('guide-review-banner--collapsed')", "The collapsed banner was not remembered.")
        evaluate(other, "document.querySelector('.guide-review-banner__toggle').click(); true")
        wait_for(other, "!banner().classList.contains('guide-review-banner--collapsed') && btn(banner(), 'Finish my review')")

        rnd["state"] = "PAST_DUE"
        load(other, STATIC, "banner() !== null")
        check(other, "bannerText().includes('The review period for Round 1 ended on') && bannerText().includes(%s) && bannerText().includes('Your review is still welcome.') && btn(banner(), 'Finish my review') && banner().dataset.state === 'past-due'" % json.dumps(month),
              "The past-due banner was wrong.", "bannerText()")
        screenshot(other, "review-5-past-due")
        rnd["state"] = "OPEN"
        load(other, RELEASE, "banner() !== null")
        check(other, "bannerText().includes('This round is reviewing main. Open main') && banner().querySelector('.guide-review-banner__label a').href === %s" % json.dumps(STATIC),
              "On another label, the banner did not point to the round's label.", "bannerText()")

        # ---- The topic team: every question, read-only ----
        author = open_profile("ihg_review_author", mock_hub.AUTHOR, True, STATIC + "?lens=review", "Q(%s) !== undefined" % json.dumps(Q1))
        check(author, "banner() === null && yr() === null && !document.querySelector('.guide-answer-form') && !strip('review').querySelector('.guide-lens-due')",
              "The topic team saw a reviewer's banner or answer forms.")
        check(author, "Q(%s).textContent.includes('Test Reader, Example Organization: No') && Q(%s).textContent.includes('Dana Reviewer') && Q(%s).querySelector('.guide-question-tally') && Q(%s).querySelector('.guide-question-manage') && !Q(%s)" % (json.dumps(Q1), json.dumps(Q1), json.dumps(Q1), json.dumps(Q1), json.dumps(Q7)),
              "The topic team did not see answers with names, the tally, and the link to InteropHub.")
        check(author, "Q(%s).textContent.includes('Not answered by')" % json.dumps(Q3), "The topic team did not see who has not answered.")
        check(author, "document.querySelectorAll('.guide-question-marker').length === 4", "The topic team did not see the question markers.")
        screenshot(author, "review-6-topic-team", "document.getElementById('detail').scrollIntoView(); true")

        # ---- A reader who is neither ----
        visitor = open_profile("ihg_review_visitor", VISITOR)
        check(visitor, "banner() === null && yr() === null && !document.querySelector('.guide-question-marker') && !document.querySelector('.guide-question-card') && document.querySelector('#guide-whole-document button') !== null",
              "A reader outside the round saw review features, or lost the whole-document button.")

        # ---- Older hubs ----
        hub.state.features = ["document-anchor", "review-rounds"]
        load(reader, STATIC, signed_in(mock_hub.READER) + " && banner() !== null")
        check(reader, "!bannerText().includes('question') && !document.querySelector('.guide-question-marker') && !document.querySelector('.guide-question-card') && !yr().textContent.includes('question')",
              "A hub without review-questions still showed questions.", "bannerText()")
        hub.state.features = ["review-rounds", "review-questions"]
        load(reader, STATIC, signed_in(mock_hub.READER) + " && banner() !== null")
        check(reader, "document.getElementById('guide-whole-document') === null && document.querySelectorAll('.guide-question-marker').length === 4",
              "A hub without document-anchor still offered whole-document comments.")
        hub.state.features = None
        load(reader, STATIC + "?lens=review", signed_in(mock_hub.READER))
        time.sleep(1)
        check(reader, "banner() === null && yr() === null && document.getElementById('guide-whole-document') === null && !document.querySelector('.guide-question-marker') && !strip('review').querySelector('.guide-lens-due')",
              "Against a hub without review rounds (404), the guide showed review features.")
        # It asks once; refreshes do not ask again.
        reads = hub.state.review_reads
        for _ in range(2):
            evaluate(reader, "document.dispatchEvent(new Event('visibilitychange')); true")
            time.sleep(1)
        assert hub.state.review_reads == reads, "The guide kept asking a hub without review rounds for the round."
        # A hub whose features leave out review-rounds is never asked.
        hub.state.features = ["document-anchor"]
        reads = hub.state.review_reads
        load(reader, STATIC, signed_in(mock_hub.READER))
        time.sleep(1)
        assert hub.state.review_reads == reads, "The guide asked a hub without review-rounds for the round."
        check(reader, "banner() === null && document.getElementById('guide-whole-document') !== null",
              "A hub that lists features without review-rounds showed review features.")
        print("Review rounds check passed: banner states, Your review, finish and edit, step-out and undo, whole-document comments and the Overall group, questions of every type, drafts, the topic team's view, and older hubs.")
    finally:
        for process in processes: process.terminate()
        for process in processes:
            try: process.wait(timeout=5)
            except subprocess.TimeoutExpired: process.kill()
        for profile in profiles: profile.cleanup()
        static.shutdown(); hub.shutdown(); static.server_close(); hub.server_close()


if __name__ == "__main__": main()

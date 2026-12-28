"""How a plain request is read: the shape of the sentence first, then its words.

A request is split into clauses, and each clause is one of four things:

* a **command** ("fix the total", "can you add dark mode"): it starts, after
  any politeness, with a verb. Only a command can ask for a change.
* a **question** ("why is the page slow"): it is answered, never acted on.
* a **complaint** ("the button looks weird"): something is wrong with what
  exists, so it is a defect (or a speed or looks problem).
* anything else is ignored.

Once a sentence is asking, the verbs that follow in it are part of the question
("how do I add a page and change the title?"), not orders.

The verb says what kind of work it is; the last noun of its object says what the
work is on ("a video player" is a player, "a launch video" is a video). When
none of that settles one kind of work, the reading says so and the caller asks.

This module grants nothing. It can only narrow: a question or a "don't change
anything" makes the reading read-only, and a wish to wipe work, to send something
out, or to repeat an earlier talk stops for the person. An agent may declare
what kind of work was asked for; the caller applies these narrowings on top.
"""

from __future__ import annotations

import re

WRITE, READ, LEAVE, CONTINUE = "write", "read", "leave", "continue"


def _words(text: str) -> frozenset[str]:
    return frozenset(text.split())


FIX = _words("fix repair debug solve resolve patch correct unbreak mend")
ADD = _words("add implement include integrate support introduce enable connect wire")
CHANGE = _words(
    "change update rename replace set move remove delete drop swap edit tweak adjust center centre "
    "align resize increase decrease reduce hide show put turn switch upgrade bump use improve "
    "rewrite reword rephrase shorten lengthen"
)
TIDY = _words("refactor clean tidy simplify restructure reorganise reorganize deduplicate extract split "
              "untangle convert migrate port")
SPEED = _words("speed optimise optimize")
RESTYLE = _words("redesign restyle revamp rebrand modernise modernize polish beautify refresh rework")
MAKE = _words("make build create start design write draft record produce generate compose draw sketch film "
              "shoot code develop prepare scaffold")
JUDGE = _words("review audit assess critique evaluate rate roast inspect")
PROVE = _words("verify check confirm validate prove test run")
LOOK = _words("explain tell describe summarise summarize understand walk read look find search see "
              "investigate analyse analyze compare list teach diagnose profile figure give know learn")
SHIP = _words("deploy publish ship release push launch send")
# Also leaves the machine or spends money, but only as an order with an object:
# "email the client", not "the post editor".
OUTWARD = _words("buy purchase pay subscribe email tweet post share upload submit")
# After "explain the edit flow and ...", a verb is a second order only if an object opens
# like one: "and fix it" is, "and delete dialog" names another thing to explain.
OPENS_OBJECT = _words("a an the some any all each every my our your its this that these those it them "
                      "me us him her for about")
# "add to it" and "turn on the flag" are orders; "add to cart flows" names a thing.
PARTICLES = _words("to on up out")
PROBLEMS = _words("bugs errors failures issues problems typos")
# "upload button is broken" talks about a button; "upload builds" is an order.
NOUN_USE = re.compile(r"\b(?:is|are|was|were|should|needs?|does|doesn'?t|isn'?t|aren'?t|won'?t|"
                      r"can'?t|has|have|looks?|seems?|feels?)\b")
ALLOW = _words("let allow")
RESUME = _words("continue resume carry")
VERBS = FIX | ADD | CHANGE | TIDY | SPEED | RESTYLE | MAKE | JUDGE | PROVE | LOOK | SHIP | RESUME | ALLOW

POLITE = re.compile(
    r"^(?:please|pls|plz|hey|hi|hello|ok|okay|so|also|and|but|now|then|just|kindly|quickly|"
    r"(?:can|could|would|will) (?:you|u)(?: please| also| just)?|would you mind|"
    r"i(?:'d| would)?(?: just| only| really)? (?:want|need|like) (?:you )?to|"
    r"help me(?: to)?|let'?s|we (?:need|should|have) to|we should|you should|go ahead and|try to|"
    r"why don'?t (?:you|we))\b[\s,:]*"
)
# Only these still make an order of a sentence that ends in "?": "so remove it?" asks.
REQUEST_OPENER = re.compile(
    r"\b(?:please|pls|plz|kindly|(?:can|could|would|will) (?:you|u)|would you mind|"
    r"(?:want|need|like) you to|help me|go ahead and|why don'?t (?:you|we))\b"
)
WANT = re.compile(r"^(?:i|we)(?:'d| would)?(?: just| only| really)? (?:want|need|like|love)\s+(?!to\b)")
# "don't change X" is not an order; "not loading" and "never saves" are complaints.
NEGATED = re.compile(r"^(?:don'?t|do not|never|no need to|without|not)\b")
STILL_A_COMPLAINT = re.compile(r"^(?:never|not)\b")
# Only a wholesale "change nothing" counts: "without touching the header" still asks for a change.
HANDS_OFF = re.compile(
    r"\b(?:(?:don'?t|do not|without) (?:(?:make|making) )?(?:any )?(?:chang|touch|edit|modif|writ|fix)\w*"
    r"(?! anything else| any other)(?= anything\b| any\b| it\b| yet\b| the code\b| a thing\b|\s*(?:[,.!?;]|$))|"
    r"no (?:code )?changes|(?:just|only) (?:tell|explain|show|look|review|report|answer)\w*|read[- ]only)\b"
)
# What it takes to order something in a sentence that is already asking.
OUTRIGHT = re.compile(r"\b(?:please|pls|plz|can you|could you|would you|i want you to|go ahead)\b")
QUESTION = re.compile(
    r"^(?:why|how|what|what's|whats|where|when|which|who|is|are|am|does|did|has|have|was|were|"
    r"should|shall|can|could|would|will|do (?:you|i|we|they|these|those|the)|"
    r"(?:isn'?t|aren'?t|doesn'?t|didn'?t|won'?t|can'?t|shouldn'?t|couldn'?t|wouldn'?t|haven'?t|hasn'?t|"
    r"wasn'?t|weren'?t|don'?t) (?:this|that|it|the|my|our|your|there|you|we|i|these|those))\b"
)
# Not an order, but wondering out loud: "any idea why ...", "not sure whether ...".
WONDERING = re.compile(r"\b(?:why|whether|any idea|wonder\w*|not sure|unsure|curious|thoughts)\b")
# Everyday two-word verbs, said the one-word way.
PHRASES = (
    (r"(?:take|have) a (?:quick )?look(?: at)?", "look at"),
    (r"just checking", "check"),
    (r"sort(?:ing)? out", "fix"),
    (r"get(?:ting)? rid of", "remove"),
    (r"throw(?:ing)? in", "add"),
    (r"hook(?:ing)? up", "connect"),
    (r"(?:spruce|freshen|jazz)(?:ing)? up", "restyle"),
    (r"tighten(?:ing)? up", "tidy"),
    (r"give ((?:it|this|(?:the|my|our) \w+)) (?:a |an )?(?:facelift|makeover|refresh|new look|fresh look)",
     r"restyle \1"),
    (r"let me (?:know|see|understand)", "tell me"),
    (r"(?:go|going) (?:live|public)", "publish"),
    (r"(?:put|get|make) (it|this|that|(?:my|the|our) \w+) (?:online|live|public)", r"publish \1"),
)
# "build is failing", "design looks dated": the first word is a noun, not an order.
STATEMENT = re.compile(
    r"^\w+ (?:is|are|was|fails?|failed|failing|broken|crash\w*|breaks?|doesn'?t|does not|isn'?t|won'?t|"
    r"keeps?|has|looks?|seems?|feels?)\b"
)

SLOW = re.compile(r"\b(?:slow\w*|sluggish|lag|lags|laggy|lagging|takes (?:forever|ages|too long|so long)|latency)\b")
FASTER = re.compile(
    r"\b(?:faster|quicker|snappier|performance|(?:load|loading|response|start\w*) (?:time|speed)|"
    r"load\w* (?:fast|quick)\w*|bundle size|memory (?:use|usage)|speed)\b"
)
BROKEN = re.compile(
    r"\b(?:broke|broken|breaks?|crash\w*|errors?|exception|fail\w*|bugs?|buggy|freez\w*|frozen|hangs?|"
    r"stuck|leak\w*|off[- ]by[- ](?:one|\d)|wrong\w*|incorrect\w*|glitch\w*|weird|odd|strange|messed up|cut ?off|"
    r"overlap\w*|misaligned|blank|missing|disappear\w*|unresponsive|jumping|flicker\w*|typos?|does nothing|nothing happens|twice|keeps? \w+ing|no way to|"
    r"(?:looks?|feels?|is|seems?) off|"
    # Refusing to do its job, whatever the job is.
    r"(?:won'?t|will not|refuses? to|fails? to|stopped) \w+|"
    r"(?:doesn'?t|does not|don'?t|do not|didn'?t|isn'?t|is not|aren'?t|are not|not|can'?t|cannot|never) "
    r"(?:\w+ )?(?:work|load|show|open|save|send|respond|submit|render|play|appear|start|log|sign|close)\w*)\b"
)
DATED = re.compile(
    r"\b(?:ugly|boring|dated|outdated|cheap|generic|bland|cluttered|amateur\w*|plain|old[- ]fashioned|"
    r"cramped|crowded|squished|squashed|uneven|inconsistent|huge|tiny|too (?!long\b|slow\b|late\b)\w+)\b"
)
# A wish about the look or feel, said as a statement.
SHOULD_LOOK = re.compile(r"\bshould (?:look|feel)\b")

# An order to wipe work. Always stops for the person, whatever an agent declares, so it
# is read broadly: a false alarm costs one question.
_THE_LOT = (
    r"(?:(?:all|every|(?:the )?entire|(?:the )?whole)(?: (?:of )?(?:the|my|our|these|those))?(?: \w+(?:'s)?){0,2}? "
    r"(?:files?|folders?|code|codebase|data|database|tables?|rows?|records?|users?|accounts?|posts?|photos?|"
    r"pictures?|pages?|history|project|repo(?:sitory)?|site|website|app|work|content|customers?|orders?|"
    r"messages?|emails?|branch(?:es)?|commits?|stuff|things?)|"
    r"(?:the|my|our|this) (?:database|db|data|codebase|repo(?:sitory)?|project|folder|history|files|site|website|"
    r"app|account|work))"
)
_WHOLE = _THE_LOT + r"(?=\s*(?:$|[.,!?;]|(?:and|but|then|please|now|completely|entirely|in|from|on|of|inside|under|so|with)\b))"
DESTRUCTIVE = re.compile(
    r"(?:(?:you (?:can|may) |time to |feel free to |go (?:and )?)?"
    r"(?:\b(?:wip(?:e|es|ing)|nuk(?:e|es|ing)|purg(?:e|es|ing)|destroy(?:s|ing)?|eras(?:e|es|ing)|"
    r"factory[- ]reset|force[- ]push|rm -rf)\b|"
    r"\b(?:delet(?:e|es|ing)|remov(?:e|es|ing)|drop(?:s|ping)?|clear(?:s|ing)?|reset(?:s|ting)?|trash(?:ing)?|"
    r"empty(?:ing)?|overwrit(?:e|es|ing)|throw(?:ing)? away|scrap(?:ping)?|bin(?:ning)?) "
    r"(?:out )?(?:everything\b|(?:it|them|this|that) all\b|all of (?:it|them|this|that)\b|" + _WHOLE + r")|"
    r"\bthrow (?:it |them |this )?(?:all |everything )?away\b))|"
    r".*\beverything (?:gone|deleted|wiped|removed|erased)\b"
)
# "i want the database deleted", "the files should be wiped"
WIPED = re.compile(r"(?:\beverything|" + _THE_LOT + r") (?:(?:to |should |must )?(?:be|get) )?"
                   r"(?:deleted|removed|wiped|erased|cleared|dropped|destroyed|purged)\b")
# "published at the top of the page" places something on screen; it sends nothing out.
_NOT_A_SPOT = (
    r"(?!\s+(?:the )?(?:\w+ )?(?:sidebar|header|footer|top|bottom|left|right|corner|middle|list|table|column|"
    r"card|page|panel|menu|feed|section|form|modal|dashboard|console|log)\b)"
)
# "i want the site published", "get the newsletter sent"
SHIPPED = re.compile(
    r"(?:\b(?:get|have|want|need|like)\b.*|\b(?:be|gets?)) "
    r"(?<!as )(?<!marked )(?:"
    # Naming where it goes ("uploaded to s3", "live on vercel") is still publishing.
    r"(?:published|deployed|posted|released|shipped|uploaded|online|live)(?=\s+(?:to|on)\b)|"
    r"(?:published|deployed|posted|released|shipped|uploaded|online|live)(?=\s+(?:at|in)\b" + _NOT_A_SPOT + r")|"
    r"sent(?=\s+(?:out\s+)?to\b" + _NOT_A_SPOT + r")|"
    r"(?:published|deployed|sent|posted|released|shipped|uploaded|emailed|tweeted|online|live)"
    r"(?=\s*(?:$|[.,!?;]|(?:today|now|tonight|tomorrow|please|asap)\b)))|"
    r"\b(?:get|have|want|need|like)\b.*\b(?:emailed|tweeted|sent (?:out )?to (?:everyone|everybody|all|my|our))\b"
)


# "it keeps deleting all my files", "the bug where it wipes the database"
REPORTED = re.compile(r"\b(?:keeps?(?: on)?|(?:where|which) (?:it |the \w+ )?)\s*$")


def _orders_wipe(bare: str) -> bool:
    if DESTRUCTIVE.match(bare):
        return True
    found = DESTRUCTIVE.search(bare) or WIPED.search(bare)
    if not found:
        return False
    before = bare[: found.start()]
    if re.search(r"(?:without|not|never|n't|stop|prevent|avoid)\s*$", before):
        return False
    # Telling what goes wrong orders nothing; a wish, or "by deleting", does.
    if WANT.match(bare) or re.search(r"\bby \w+ing\b", bare):
        return True
    return not (REPORTED.search(before) or (BROKEN.search(bare) and bare.partition(" ")[0] not in VERBS))


# Points back at a talk this request does not carry.
EARLIER = re.compile(
    r"\b(?:(?:like|as|same as) (?:we|you|i) (?:said|discussed|talked about|mentioned|agreed|did|described|asked|suggested)|"
    r"how (?:it|this|that|things?) (?:was|were|looked|used to be) (?:before|earlier|yesterday|last time)|"
    r"(?:what|the (?:thing|one|stuff|change|idea|fix|version|way)s?) (?:that )?(?:we|you|i) "
    r"(?:said|discussed|talked about|were (?:talking|discussing)|mentioned|agreed|suggested|recommended|proposed|"
    r"(?:did|asked(?: for)?) (?:before|earlier|yesterday|last time))|"
    r"(?:like|as|same (?:thing |way )?as) (?:before|last time|earlier|yesterday)|"
    r"(?:that|the) other (?:thing|one|stuff)|(?:that|the) (?:thing|one|stuff) (?:from )?(?:before|earlier|yesterday|last time)|"
    r"do (?:that|it|the same)(?: thing)? again|you know (?:what i mean|the one|which one)|"
    r"(?:that|the) thing(?! (?:that|which|where|when|with|on|in|at|for|to|of)\b)|"
    r"(?:from|in) (?:our|the) (?:last )?(?:chat|conversation|call|meeting))\b"
)
STYLISH = re.compile(
    r"\b(?:premium|modern\w*|elegant|nicer|prettier|beautiful|professional|sleek|fresh\w*|polished|pop|"
    r"stylish|classy|cleaner|minimal\w*|expensive|luxur\w*|responsive|mobile[- ]friendly|look\w*|feel\w*)\b"
)
TIDIER = re.compile(r"\b(?:readable|maintainable|simpler|cleaner code|less (?:messy|repetiti\w*)|"
                    r"unused|dead code|duplicat\w*)\b")
WORKING = re.compile(r"\b(?:work|works|working|pass|passes|stop \w+ing)\b")
# Says nothing about what should be different.
VAGUE = re.compile(r"\b(?:better|good|great|nice|cool\w*|awesome|right)\b")
GOODNESS = re.compile(r"\b(?:good|any good|bad|ok|okay|solid|secure|safe|clean|well[- ]written|ready)\b")

# Things that stand on their own: asking for one starts a new piece of work.
MEDIA = _words(
    "logo logos video videos poster flyer brochure illustration animation trailer reel post tweet thread "
    "article essay newsletter deck presentation slides pitch thumbnail brand identity resume cv story book "
    "campaign caption email letter"
)
SITES = _words("website site portfolio game installation app store shop")
CODE = _words("function functions method class module file files variable script code test tests endpoint api "
              "component hook query schema")
LOOKS = _words("design layout typography styling style styles spacing theme look ui ux interface palette")
VISUAL = LOOKS | SITES | _words(
    "page homepage screen header footer hero navbar menu button card form dashboard sidebar modal section "
    "text font heading title"
)
ANAPHOR = ("it", "this", "that", "things")
OPINION = _words("review audit critique feedback opinion thoughts check")
# Wanting one of these is wanting to be told something.
TOLD = OPINION | _words("explanation summary report walkthrough answer advice overview idea ideas list breakdown")
PLACED = re.compile(r"^(?:on|under|above|below|next to|beside)\b")
CUT = re.compile(
    r"\b(?:for|about|of|with|to|in|on|at|from|that|which|so|using|where|when|because|into|like|as|by)\b"
)
DETERMINER = _words("a an the some my our your this that these those its new me us him her them")
CHANGE_OF = _words("look feel work load run pass more less be bigger smaller larger faster slower support stop")


# An action word can also be the name of a part of the product: "the publish button".
# The verb decides. A verb that changes the part leaves the word a name; any other
# verb may be doing the action, and then every word stops as before.
NAMING_VERBS = FIX | ADD | TIDY | RESTYLE | _words(
    "change update rename replace move remove delete drop swap edit tweak adjust center centre align "
    "resize increase decrease reduce hide improve rewrite reword make"
)
OPERATE = _words("go press click hit tap run execute trigger fire send")
_ACTION = r"(?:deploy|ship|publish|wipe|nuke|purge|destroy|erase|delete|remove|drop|clear|reset|trash)"
_PART = (
    r"(?:button|link|icon|tab|menu|page|screen|form|dialog|modal|popup|banner|label|toggle|checkbox|"
    r"dropdown|field|panel|section|script|function|method|handler|component|endpoint|feature|flow|step|"
    r"option|shortcut|tooltip)(?:s|es)?\b"
)
_PLAIN_WORD = (
    r"(?!(?:a|an|the|this|that|these|those|my|our|your|its|it|them|me|us|him|her|and|or|to|of|on|in|"
    r"for|with|at|from|by|so|then|now|is|are|be|if|when)\b)[\w'-]+"
)


def _named(action: str) -> re.Pattern:
    return re.compile(
        rf"\b(?:the|a|an|my|our|your|this|that|these|those|its) (?:{_PLAIN_WORD} ){{0,2}}?"
        rf"(?P<action>{action})(?=(?: {_PLAIN_WORD}){{0,2}}? {_PART})"
    )


NAMED = _named(_ACTION)
# Other things a part can be called: "the send button". Set aside before looking for _DOING.
ANY_NAMED = _named(
    rf"(?:{_ACTION}|send|post|email|upload|share|submit|release|push|launch|pay|buy|purchase|subscribe|tweet|run)"
)
# A word that can mean doing it, going live or reaching people. One anywhere else in the
# request and every word stops as before.
_DOING = re.compile(
    r"\b(?:go|goes|going|gone|press\w*|click\w*|hit|hits|hitting|tap|taps|tapped|tapping|run|runs|running|"
    r"execut\w+|trigger\w*|fire[sd]?|firing|send\w*|sent|deploy(?:s|ed|ing)?|publish(?:es|ed|ing)?|"
    r"ship(?:s|ped|ping)?|releas\w+|launch\w*|push\w*|buy\w*|bought|purchas\w+|pay|pays|paid|paying|"
    r"subscrib\w+|email\w*|tweet\w*|post|posts|posted|posting|shar(?:e|es|ed|ing)|upload\w*|submit\w*|"
    r"use[sd]?|using|start\w*|wip\w+|nuk\w+|purg\w+|destr\w+|eras\w+|live|online|public)\b"
)
_NEW_NAME = re.compile(r"^(rename .+? to )[\w-]+$")  # "rename the tab to Go": a label
# "nothing happens when I click it" describes the fault.
_SYMPTOM = re.compile(
    r"\bwhen (?:(?:i|we|they|someone|users?|people) (?:click|press|tap)\w*|(?:clicked|pressed|tapped))\b|"
    r"\b(?:can'?t|cannot) (?:click|press|tap)\b"
)
# Where a named part may stand: the object of the verb, or saying where something is.
ONLY_TESTS = re.compile(
    r"(?:(?:the|all|my|our|unit) )*(?:[\w-]+ )?tests?(?=\s*(?:$|[.,!?;]|(?:for|on|of|again|first|now)\b))"
)
NAMED_AS = re.compile(r"^(?:\w+ (?:up )?)?$|\b(?:on|of|in|for|to|under|above|below|beside|inside|near|next to) $")
# "... and the publish toggle": a second object, with no verb of its own.
ANOTHER_PART = re.compile(rf"(?:the|a|an|my|our|your|this|that|these|those|its) (?:{_PLAIN_WORD} ){{0,3}}{_PART}")
SUBJECT_FIRST = _words("a an the my our your this that these those its it nothing when")


def _changes_or_reports(bare: str) -> bool:
    """An order to change something, or a report of what is wrong with it."""
    words = bare.split()
    if re.search(r"\bby \w+ing\b", bare):  # "fix it by pressing it" presses it
        return False
    if words[0] in NAMING_VERBS or ANOTHER_PART.fullmatch(bare):
        return True
    if words[0] in SUBJECT_FIRST:
        return any(found.search(bare) for found in (BROKEN, SLOW, DATED, SHOULD_LOOK))
    return len(words) == 1 and words[0] not in VERBS | OPERATE | {"quoted"}  # "bolder", "thanks"


def _bare_clauses(text: str) -> list[str]:
    sentences = re.split(r"(?<=[.!?;])\s+", text)
    clauses = [_strip_polite(clause)[0] for sentence in sentences for clause in _clauses(sentence)]
    return [clause for clause in clauses if clause]


def _plain(request: str) -> str:
    return re.sub(r"\s+", " ", str(request or "").lower().replace("’", "'")).strip()


def _spoken(request: str) -> str:
    """The request with quoted text set aside and two-word verbs said the one-word way."""
    text = re.sub(r'"[^"]*"|“[^”]*”|`[^`]*`', " quoted ", _plain(request))
    text = re.sub(r"\s+", " ", text).strip()
    for phrase, verb in PHRASES:
        text = re.sub(rf"\b{phrase}\b", verb, text)
    return text


def _blank_names(text: str, named: re.Pattern) -> str:
    for clause in _bare_clauses(text):
        blanked = clause
        for found in reversed(list(named.finditer(clause))):
            if NAMED_AS.search(clause[: found.start()]):
                blanked = blanked[: found.start("action")] + "quoted" + blanked[found.end("action"):]
        text = text.replace(clause, blanked, 1)
    return text


def _may_be_done(spoken: str) -> bool:
    clauses = _bare_clauses(_blank_names(spoken, ANY_NAMED))
    rest = " . ".join(_NEW_NAME.sub(r"\1quoted", clause) for clause in clauses)
    return bool(_DOING.search(_SYMPTOM.sub(" ", rest)))


def unnamed(request: str) -> str:
    """The request, lower-cased, with action words that only name a part blanked out.

    All or nothing: one clause that is neither a change nor a report leaves every word
    in place, because it may be asking to use the part that was named.
    """
    text = _plain(request)
    # A new line starts a new clause, punctuated or not.
    clauses = [
        clause for line in str(request or "").splitlines() for clause in _bare_clauses(_spoken(line))
    ]
    if not all(map(_changes_or_reports, clauses)) or _may_be_done(_spoken(request)):
        return text
    return _blank_names(text, NAMED)


def _head(phrase: str) -> tuple[str, bool, str]:
    """(head noun, points at something that exists, the words after the noun)."""
    words = phrase.split()
    while words and words[0] in ("me", "us"):
        words = words[1:]
    definite = bool(words) and words[0] in ("the", "my", "our", "your", "this", "that", "these", "those", "its", "it")
    if words and words[0] in ("it", "this", "that") and (len(words) == 1 or words[1] not in VISUAL | CODE | MEDIA):
        return words[0], True, " ".join(words[1:])
    joined = " ".join(words)
    cut = CUT.search(joined)
    before, after = (joined[:cut.start()], joined[cut.start():]) if cut else (joined, "")
    nouns = [word for word in before.split() if word not in DETERMINER]
    if not nouns:
        return "", definite, after
    # "the homepage feel more premium", "the logo bigger": the noun ends where
    # the description of the wanted change begins.
    for index, word in enumerate(nouns[1:], start=1):
        if word in CHANGE_OF or STYLISH.fullmatch(word) or SLOW.fullmatch(word):
            return nouns[index - 1], definite, (" ".join(nouns[index:]) + " " + after).strip()
    return nouns[-1], definite, after


def _command(verb: str, rest: str, sentence: str) -> tuple[str, str]:
    """(mode, family) for one order. An empty family means "not settled"."""
    head, definite, tail = _head(rest)
    if verb in RESUME or verb in ("keep", "pick"):
        return CONTINUE, "continue-project"
    if verb in SHIP | OUTWARD:
        return LEAVE, ""
    if verb in ALLOW:
        # "let visitors book a slot" adds that ability.
        return (WRITE, "feature") if rest else (WRITE, "")
    if verb in JUDGE or (head in OPINION and verb in LOOK | PROVE | MAKE):
        return READ, "audit"
    if verb in PROVE:
        return READ, "verification"
    # "show the price on each card" places something; "show the error log" asks to see it.
    seeing = verb == "show" and (
        rest.startswith(("me", "us")) or sentence.endswith("?") or not PLACED.match(tail)
    )
    if verb in LOOK or seeing:
        if SLOW.search(sentence) or FASTER.search(sentence):
            return READ, "performance"
        return READ, "bug" if BROKEN.search(sentence) else "research"
    if verb in FIX:
        return WRITE, "performance" if SLOW.search(sentence) else "bug"
    if verb in SPEED:
        return WRITE, "performance"
    if verb in TIDY:
        return WRITE, "refactor"
    if verb in RESTYLE:
        return WRITE, "refactor" if head in CODE else "ui-redesign"
    if head in ("test", "tests") and verb in ADD | MAKE and not definite:
        return WRITE, "tests"
    if verb in ADD:
        return WRITE, "feature"
    if verb in CHANGE:
        if FASTER.search(rest) or SLOW.search(rest):
            return WRITE, "performance"
        if TIDIER.search(rest) or (verb == "rename" and CODE & set(rest.split()[:3])):
            return WRITE, "refactor"
        if head in LOOKS:
            return WRITE, "ui-redesign"
        if verb == "improve":
            if head in VISUAL:
                return WRITE, "ui-redesign"
            return WRITE, "" if head in ANAPHOR or not head else "feature"
        return WRITE, "feature"

    # MAKE: either something new, or a change to something that already exists.
    alone = head in MEDIA | SITES
    if verb == "make" and definite and (tail or not alone):
        wanted = tail if head in ANAPHOR or tail else rest
        if FASTER.search(wanted):
            return WRITE, "performance"
        if WORKING.search(wanted):
            return WRITE, "bug"
        if TIDIER.search(wanted):
            return WRITE, "refactor"
        if STYLISH.search(wanted) and (head in VISUAL or head in ANAPHOR):
            return WRITE, "ui-redesign"
        unsaid = head in ANAPHOR and (not wanted.strip() or VAGUE.search(wanted))
        return WRITE, "" if unsaid or not head else "feature"
    if alone or re.search(r"\blanding page\b", rest):
        return WRITE, "new-project"
    return WRITE, "feature" if head else ""


def _clauses(sentence: str) -> list[str]:
    parts = re.split(r",|:|\band\b|\bbut\b|\bthen\b|\bplus\b| - | — ", sentence)
    return [part.strip(" .!?;") for part in parts if part.strip(" .!?;")]


def _strip_polite(clause: str) -> tuple[str, bool]:
    polite = False
    while True:
        match = POLITE.match(clause)
        if not match or not match.group(0):
            return clause, polite
        polite = True
        clause = clause[match.end():]


def read(request: str) -> dict:
    """Read one request.

    Returns ``family`` ("" when not settled), ``read_only``, ``commands`` (the
    write families that were ordered), ``conflict`` (two kinds ordered at once),
    ``ship`` (something was ordered to leave the machine), ``destructive`` (an
    order to wipe work), ``earlier`` (it points at an earlier talk),
    ``question`` and ``reason``.
    """
    text = unnamed(_spoken(request))
    orders: list[tuple[str, str]] = []
    questions: list[str] = []
    complaints: list[str] = []
    destructive = False
    for sentence in (part for part in re.split(r"(?<=[.!?;])\s+", text) if part):
        asked = False
        why = False
        looked = False
        for clause in _clauses(sentence):
            bare, polite = _strip_polite(clause)
            if not bare:
                continue
            requested = bool(REQUEST_OPENER.search(clause[: len(clause) - len(bare)]))
            # "how about adding a footer" suggests an order; with "?" it only asks.
            if bare.startswith("how about ") and not sentence.endswith("?"):
                word, _, rest = bare[len("how about "):].partition(" ")
                stem = word.removesuffix("ing")
                if word != stem:
                    bare, polite = f"{stem if stem in VERBS else stem + 'e'} {rest}", True
            verb, _, rest = bare.partition(" ")
            # "delete this file?" asks; "can you delete this file?" orders.
            question = bool(QUESTION.match(bare)) and not (polite and verb in VERBS) or (
                sentence.endswith("?") and not requested and verb in VERBS
            )
            if NEGATED.match(bare) and not question and not WONDERING.search(bare):
                if not (STILL_A_COMPLAINT.match(bare) and BROKEN.search(bare)):
                    continue
            if question:
                questions.append(sentence)
                asked = True
                why = why or bare.startswith(("why", "what's wrong", "whats wrong"))
                continue
            outright = bool(OUTRIGHT.search(clause))
            if not (asked and not outright):
                destructive = destructive or _orders_wipe(bare)
                if SHIPPED.search(bare) and (WANT.match(bare) or not BROKEN.search(bare)):
                    orders.append((LEAVE, ""))
                    continue
            want = WANT.match(bare)
            if want:
                wanted = bare[want.end():]
                head, definite, tail = _head(wanted)
                if asked and not outright:
                    continue
                if head in TOLD:
                    orders.append((READ, "audit" if head in OPINION else "research"))
                elif head and head != "help":
                    if definite or tail.startswith("to be"):
                        family = "ui-redesign" if STYLISH.search(tail) else "feature"
                    else:
                        family = "new-project" if head in MEDIA | SITES else "feature"
                    orders.append((WRITE, family))
                continue
            if verb == "do":
                verb = "give"
            # "run the deploy script" does it; it is not a check.
            if (
                verb in ("run", "execute") and (outright or not asked)
                and re.search(rf"\b{_ACTION}\b", rest) and not ONLY_TESTS.match(rest)
            ):
                if re.search(r"\b(?:deploy|ship|publish)\b", rest):
                    orders.append((LEAVE, ""))
                else:
                    destructive = True
                continue
            resumes = verb in ("keep", "pick") and rest.startswith(("going", "working", "up"))
            outward = bool(rest) and verb in OUTWARD and not (
                NOUN_USE.search(rest) or BROKEN.search(bare) or SLOW.search(bare) or DATED.search(bare)
            )
            # "let me think" asks for nothing.
            asks_leave = verb in ALLOW and rest.partition(" ")[0] in ("me", "us")
            if (verb in VERBS or resumes or outward) and not asks_leave and not STATEMENT.match(bare):
                # "why does it crash, fix it" still orders the fix.
                fixes = verb in FIX and why and not sentence.endswith("?")
                if asked and not outright and not fixes:
                    continue
                mode, family = _command(verb, rest.strip(), sentence)
                if mode == WRITE and looked and not outright:
                    words = rest.split()
                    if words and words[0] in PARTICLES:
                        words = words[1:] or ["?"]
                    opener = words[0] if words else ""
                    if opener and opener not in OPENS_OBJECT and not (verb in FIX and opener in PROBLEMS):
                        continue
                looked = looked or mode == READ
                orders.append((mode, family))
                # "explain how to add it and switch it on": the rest is asked about.
                if mode == READ and re.search(r"\b(?:how|what|whether|if|why|where)\b", rest):
                    asked = True
                    why = why or "why" in rest
                continue
            if polite and verb == "help":
                continue
            if WONDERING.search(bare):
                questions.append(sentence)
                asked = True
                why = why or "why" in bare
            elif sentence.endswith("?"):
                questions.append(sentence)
                asked = True
            elif "be able to" in bare and not asked:
                orders.append((WRITE, "feature"))
            elif SHOULD_LOOK.search(bare) and not asked:
                orders.append((WRITE, "ui-redesign"))
            elif SLOW.search(bare) or BROKEN.search(bare) or DATED.search(bare):
                complaints.append(bare)

    writes = [family for mode, family in orders if mode == WRITE]
    reads = [family for mode, family in orders if mode == READ]
    hands_off = bool(HANDS_OFF.search(text))
    read_only = hands_off or (not writes and bool(reads or questions))
    complaint = " ".join(complaints)

    family, reason, conflict = "", "", []
    if any(mode == CONTINUE for mode, _ in orders):
        family, reason = "continue-project", "it asks to carry on"
    elif writes and re.search(r"\bfrom scratch\b|\bnew project\b", text):
        family, reason = "new-project", "it declares a new project"
    elif writes:
        named = list(dict.fromkeys(item for item in writes if item and item != "tests"))
        named = named or (["feature"] if "tests" in writes else [])
        for winner, loser in (("performance", "bug"), ("refactor", "performance"), ("refactor", "bug")):
            if winner in named and loser in named:
                named.remove(loser)
        if named == ["bug"] and SLOW.search(complaint):
            named = ["performance"]
        if len(named) == 1:
            family, reason = named[0], "it orders this kind of change"
        elif named:
            conflict, reason = named, "it orders more than one kind of change"
        else:
            reason = "it orders a change but not what kind"
    elif reads:
        family = next((item for item in ("audit", "performance", "bug", "verification") if item in reads), reads[0])
        reason = "it asks for a look or a judgement, not a change"
    elif questions:
        asked_text = " ".join(questions) + " " + complaint
        first = _strip_polite(questions[0])[0]
        if re.match(r"^(?:how (?:do|can|should|would) (?:i|we)|how to)\b", first):
            family = "research"
        elif SLOW.search(asked_text) or FASTER.search(asked_text):
            family = "performance"
        elif BROKEN.search(asked_text):
            family = "bug"
        elif GOODNESS.search(asked_text) or "what do you think" in asked_text:
            family = "audit"
        elif re.match(r"^(?:is|are|does|did|has|have|will|can|do)\b", first):
            family = "verification"
        else:
            family = "research"
        reason = "it is a question"
    elif complaint:
        if SLOW.search(complaint):
            family = "performance"
        elif BROKEN.search(complaint):
            family = "bug"
        else:
            family = "ui-redesign"
        reason = "it reports something wrong"
    return {
        "family": family,
        "read_only": bool(read_only),
        "commands": ["feature" if item == "tests" else item for item in writes],
        "conflict": conflict,
        "ship": any(mode == LEAVE for mode, _ in orders),
        "destructive": destructive,
        "earlier": bool(EARLIER.search(text)) and family != "continue-project",
        "question": bool(questions) and not writes,
        "reason": reason,
    }

"""Elementary lexical labels indicate topics, never legal significance."""
import re
from typing import Protocol
from app.schemas import Category


class ClauseClassifier(Protocol):
    def classify(self, text: str) -> list[Category]: ...


RULES = {
    Category.liability: r"liabilit|damages|indemnif",
    Category.modification: r"(?:modify|amend|change|update).{0,55}(?:these terms|this agreement)|unilateral.{0,30}(?:change|modif)",
    Category.removal: r"(?:remove|delete|restrict).{0,40}(?:your content|user content|content)",
    Category.jurisdiction: r"jurisdiction|courts? of|venue",
    Category.law: r"govern(?:ed|ing).{0,20}law|laws of|choice of law",
    Category.arbitration: r"arbitrat|class action",
    Category.termination: r"terminat|suspend.{0,35}(?:account|access)",
    Category.acceptance: r"(?:by using|continued use|continuing to use).{0,80}(?:agree|accept)|acceptance.{0,20}use",
    Category.collection: r"collect.{0,70}(?:data|information)|personal (?:data|information)",
    Category.sharing: r"shar(?:e|ing).{0,85}(?:third.part|partner|data|information)|disclos.{0,60}(?:data|information)|third.part.{0,50}(?:receiv|disclos)",
    Category.retention: r"retain|retention|stor(?:e|age|ing).{0,60}(?:days|years|months|long|period)",
    Category.advertising: r"advertis|cookies?|tracking|trackers",
    Category.consent: r"consent|opt.in|opt.out|permission",
    Category.deletion: r"(?:request|right).{0,60}(?:delet|eras)|(?:delet|eras).{0,60}(?:personal|your data|your information)",
    Category.portability: r"portability|export.{0,30}(?:your|personal).{0,15}(?:data|information)|machine.readable",
    Category.ai: r"train.{0,50}(?:model|ai)|(?:model|ai).{0,30}train|automated.{0,30}(?:process|decision)|machine learning",
}


class RuleClassifier:
    def classify(self, text: str) -> list[Category]:
        matches = [c for c, pattern in RULES.items() if re.search(pattern, text, re.I | re.S)]
        if not matches and re.search(r"privacy|personal data|personal information", text, re.I):
            matches.append(Category.other)
        return matches

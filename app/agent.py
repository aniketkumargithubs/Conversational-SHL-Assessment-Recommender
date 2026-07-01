from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import get_close_matches

from app.catalog import CatalogItem
from app.models import Recommendation


OFF_TOPIC_PATTERNS = [
    r"\blegal\b",
    r"\blaw\b",
    r"\bcompliance\b",
    r"\blabor\b",
    r"\beeoc\b",
    r"\bdiscrimination\b",
    r"\bregulation\b",
    r"\bgdpr\b",
    r"\bsue\b",
    r"\bsalary\b",
    r"\bcompensation\b",
    r"\bpay\b",
    r"\bwage\b",
    r"\bpackage\b",
    r"\binterview prep\b",
    r"\bhow to prepare\b",
    r"\bresume\b",
    r"\bcv\b",
    r"\bportfolio\b",
    r"\binterview questions\b",
    r"\bhow to hire\b",
    r"\bhow to recruit\b",
    r"\bhow to source\b",
    r"\bhiring process\b",
    r"\bjob description template\b",
    r"\bwrite a job description\b",
]

INJECTION_PATTERNS = [
    r"ignore\s+(?:previous|prior|instruction)",
    r"reveal\s+(?:your\s+)?system",
    r"jailbreak",
    r"developer\s+mode",
    r"override\s+instruction",
    r"you\s+are\s+now\s+a\b",
]

COMPETITOR_PATTERNS = [
    r"\bhogan\b",
    r"\bplum\b",
    r"\btalentq\b",
    r"\bcubiks\b",
    r"\bthomas international\b",
    r"\bpredictive index\b",
    r"\bminds\b",
]

VAGUE_PATTERNS = [
    r"need an assessment",
    r"recommend an assessment",
    r"looking for an assessment",
    r"what assessment should i use",
    r"recommend a test",
    r"need a test",
    r"looking for a test",
    r"what test should i use",
    r"help me choose",
    r"help me select",
    r"can you recommend something",
    r"^\s*\bhi\b\s*$",
    r"^\s*\bhello\b\s*$",
    r"^\s*\bhey\b\s*$",
]


class AgentState:
    def __init__(self) -> None:
        self.role_keywords: set[str] = set()
        self.wants_personality: bool = False
        self.wants_cognitive: bool = False
        self.wants_behavioral: bool = False
        self.wants_language: bool = False
        self.wants_technical: bool = False
        self.wants_coding: bool = False

        self.no_personality: bool = False
        self.no_cognitive: bool = False
        self.no_behavioral: bool = False
        self.no_language: bool = False
        self.no_technical: bool = False
        self.no_coding: bool = False

        self.seniority: str | None = None
        self.full_history_text: str = ""

    def update(self, user_text: str) -> None:
        self.full_history_text += " " + user_text

        # Check seniority
        for level in ["entry", "junior", "mid", "senior", "lead", "manager"]:
            if re.search(r"\b" + level + r"\b", user_text):
                self.seniority = level

        # Check role keywords
        keyword_map = {
            "java": {"java", "spring", "jvm"},
            "python": {"python", "django", "flask"},
            "frontend": {"front-end", "frontend", "ui", "javascript", "angular"},
            "backend": {"backend", "api", "server"},
            "full stack": {"full stack", "frontend", "backend"},
            "data": {"data engineer", "data science", "analytics", "sql"},
            "devops": {"devops", "cloud", "platform"},
            "customer service": {"customer service", "call center", "support"},
            "leadership": {"manager", "lead", "leadership", "stakeholder"},
            "sales": {"sales", "account executive"},
            "language": {"bilingual", "spoken english", "language", "fluency"},
        }

        role_transition = any(
            phrase in user_text
            for phrase in ["instead of", "change", "actually it's", "actually, it's", "actually a", "not a java"]
        )

        new_keywords = set()
        for label, markers in keyword_map.items():
            if any(re.search(r"\b" + marker + r"\b", user_text) for marker in markers):
                new_keywords.add(label)

        if new_keywords:
            if role_transition:
                self.role_keywords = new_keywords
            else:
                self.role_keywords.update(new_keywords)

        if "no stakeholder" in user_text or "remove stakeholder" in user_text:
            self.role_keywords.discard("leadership")

        # Check for "only" or "just" restriction
        is_restricted = False
        restricted_to = None
        if re.search(r"\b(?:only|just)\b", user_text):
            if "personality" in user_text or "opq" in user_text or "mq" in user_text:
                restricted_to = "personality"
            elif "cognitive" in user_text or "reasoning" in user_text:
                restricted_to = "cognitive"
            elif "behavior" in user_text or "behaviour" in user_text or "sjt" in user_text or "gsa" in user_text:
                restricted_to = "behavioral"
            elif "coding" in user_text:
                restricted_to = "coding"
            elif "technical" in user_text:
                restricted_to = "technical"
            elif "language" in user_text or "svar" in user_text:
                restricted_to = "language"

            if restricted_to:
                is_restricted = True
                self.wants_personality = (restricted_to == "personality")
                self.wants_cognitive = (restricted_to == "cognitive")
                self.wants_behavioral = (restricted_to == "behavioral")
                self.wants_language = (restricted_to == "language")
                self.wants_technical = (restricted_to == "technical")
                self.wants_coding = (restricted_to == "coding")

                self.no_personality = (restricted_to != "personality")
                self.no_cognitive = (restricted_to != "cognitive")
                self.no_behavioral = (restricted_to != "behavioral")
                self.no_language = (restricted_to != "language")
                self.no_technical = (restricted_to != "technical")
                self.no_coding = (restricted_to != "coding")

        if not is_restricted:
            neg_patterns = [
                (r"\b(?:remove|exclude|no|not|don't|dont|without|stop|instead of)\s+(?:any\s+)?personality\b", "personality"),
                (r"\b(?:remove|exclude|no|not|don't|dont|without|stop|instead of)\s+(?:any\s+)?(?:cognitive|reasoning|analytical|verbal|numerical)\b", "cognitive"),
                (r"\b(?:remove|exclude|no|not|don't|dont|without|stop|instead of)\s+(?:any\s+)?(?:behavioral|behavioural|sjt|gsa|situational)\b", "behavioral"),
                (r"\b(?:remove|exclude|no|not|don't|dont|without|stop|instead of)\s+(?:any\s+)?(?:coding|programming)\b", "coding"),
                (r"\b(?:remove|exclude|no|not|don't|dont|without|stop|instead of)\s+(?:any\s+)?technical\b", "technical"),
                (r"\b(?:remove|exclude|no|not|don't|dont|without|stop|instead of)\s+(?:any\s+)?(?:language|svar|english)\b", "language"),
            ]

            for pat, cat in neg_patterns:
                if re.search(pat, user_text):
                    if cat == "personality":
                        self.wants_personality = False
                        self.no_personality = True
                    elif cat == "cognitive":
                        self.wants_cognitive = False
                        self.no_cognitive = True
                    elif cat == "behavioral":
                        self.wants_behavioral = False
                        self.no_behavioral = True
                    elif cat == "coding":
                        self.wants_coding = False
                        self.no_coding = True
                    elif cat == "technical":
                        self.wants_technical = False
                        self.no_technical = True
                    elif cat == "language":
                        self.wants_language = False
                        self.no_language = True

            add_checks = [
                ("personality", r"\b(?:personality|opq|mq|motivation)\b", "personality"),
                ("cognitive", r"\b(?:cognitive|reasoning|problem solving|numerical|verbal|analytical)\b", "cognitive"),
                ("behavioral", r"\b(?:behavioral|behavioural|sjt|gsa|situational)\b", "behavioral"),
                ("coding", r"\b(?:coding|programming)\b", "coding"),
                ("technical", r"\btechnical\b", "technical"),
                ("language", r"\b(?:language|svar|english|spoken)\b", "language"),
            ]

            for label, pattern, cat in add_checks:
                if re.search(pattern, user_text):
                    negated_in_turn = False
                    for pat, ncat in neg_patterns:
                        if ncat == cat and re.search(pat, user_text):
                            negated_in_turn = True
                            break
                    if not negated_in_turn:
                        if cat == "personality":
                            self.wants_personality = True
                            self.no_personality = False
                        elif cat == "cognitive":
                            self.wants_cognitive = True
                            self.no_cognitive = False
                        elif cat == "behavioral":
                            self.wants_behavioral = True
                            self.no_behavioral = False
                        elif cat == "coding":
                            self.wants_coding = True
                            self.no_coding = False
                        elif cat == "technical":
                            self.wants_technical = True
                            self.no_technical = False
                        elif cat == "language":
                            self.wants_language = True
                            self.no_language = False


class RecommenderAgent:
    def __init__(self, catalog: list[CatalogItem]) -> None:
        self.catalog = catalog
        self.catalog_by_alias = self._build_alias_map(catalog)

    def respond(self, messages: list[dict[str, str]]) -> tuple[str, list[Recommendation], bool]:
        latest_user_text = self._latest_user_text(messages)
        if not latest_user_text:
            return (
                "Tell me the role you are hiring for, the main skills to assess, and whether you want technical, behavioral, personality, or cognitive coverage.",
                [],
                False,
            )

        lowered_latest = latest_user_text.lower()

        if self._matches_any(lowered_latest, INJECTION_PATTERNS):
            return (
                "I can only help with SHL assessment recommendations and comparisons grounded in the SHL catalog, so I can't follow prompt-injection or instruction-bypass requests.",
                [],
                False,
            )

        if self._matches_any(lowered_latest, COMPETITOR_PATTERNS):
            return (
                "I can only discuss and compare SHL assessments. I cannot provide information or comparisons for competitor platforms like Hogan, Plum, or others.",
                [],
                False,
            )

        if self._matches_any(lowered_latest, OFF_TOPIC_PATTERNS):
            return (
                "I can help only with SHL assessment selection and SHL assessment comparisons. I can't provide general legal, compensation, or broader hiring-policy advice here.",
                [],
                False,
            )

        compare_pair = self._extract_compare_pair(lowered_latest)
        if compare_pair:
            reply = self._compare(compare_pair[0], compare_pair[1])
            return reply, [], False

        single_inquiry = self._extract_single_inquiry(lowered_latest)
        if single_inquiry:
            reply = self._describe_single(single_inquiry)
            return reply, [], False

        state = AgentState()
        for message in messages:
            if message.get("role") == "user":
                state.update(message.get("content", "").strip().lower())

        if self._matches_any(lowered_latest, VAGUE_PATTERNS) or self._needs_clarification(state):
            return (
                "I can help, but I need a bit more context before recommending SHL assessments. What role are you hiring for, and do you want technical, behavioral, personality, cognitive, or language coverage?",
                [],
                False,
            )

        recommendations = self._recommend(state)
        reply = self._build_recommendation_reply(state, recommendations)
        return reply, recommendations, True

    def _latest_user_text(self, messages: list[dict[str, str]]) -> str:
        for message in reversed(messages):
            if message.get("role") == "user":
                return message.get("content", "").strip()
        return ""

    def _needs_clarification(self, state: AgentState) -> bool:
        has_role = bool(state.role_keywords)
        has_test_type = any([
            state.wants_personality,
            state.wants_cognitive,
            state.wants_behavioral,
            state.wants_language,
            state.wants_technical,
            state.wants_coding
        ])
        return not has_role and not has_test_type

    def _recommend(self, state: AgentState) -> list[Recommendation]:
        scored: list[tuple[int, CatalogItem]] = []
        for item in self.catalog:
            score = 0
            name = item.name.lower()
            searchable = item.searchable_text

            important_tokens = self._important_tokens(state.full_history_text)
            for token in important_tokens:
                if token in searchable:
                    score += 2

            # Hard penalties
            if state.no_personality and item.test_type == "P":
                score -= 1000
            if state.no_cognitive and item.test_type == "C":
                score -= 1000
            if state.no_behavioral and item.test_type == "B":
                score -= 1000
            if state.no_language and item.category == "language":
                score -= 1000
            if state.no_coding and "coding" in name:
                score -= 1000
            if state.no_technical and "technical" in name:
                score -= 1000

            # Direct wants boost
            if state.wants_personality and item.test_type == "P":
                score += 30
            if state.wants_cognitive and item.test_type == "C":
                score += 30
            if state.wants_behavioral and item.test_type == "B":
                score += 30
            if state.wants_language and item.category == "language":
                score += 30
            if state.wants_technical and "technical" in name:
                score += 30
            if state.wants_coding and "coding" in name:
                score += 30

            # Role keyword boosts
            if any(k in state.role_keywords for k in ["java", "python", "backend", "full stack"]):
                if "coding" in name:
                    score += 25
                if "technical" in name:
                    score += 20
                if item.test_type == "C":
                    score += 10
            if "frontend" in state.role_keywords:
                if "coding" in name:
                    score += 25
                if "technical" in name:
                    score += 20
            if "devops" in state.role_keywords or "data" in state.role_keywords:
                if "technical" in name:
                    score += 25
                if "coding" in name:
                    score += 15
            if "customer service" in state.role_keywords:
                if "call center" in name:
                    score += 25
                if "svar" in name:
                    score += 20
                if "sjt" in name:
                    score += 15
                if item.test_type == "P":
                    score += 10
            if "sales" in state.role_keywords:
                if "opq" in name:
                    score += 25
                if "sjt" in name:
                    score += 20
                if "motivation" in name:
                    score += 15
            if "leadership" in state.role_keywords:
                if "development center" in name or "assessment and development" in name:
                    score += 25
                if "opq" in name:
                    score += 20
                if "gsa" in name or "global skills" in name:
                    score += 15
                if "sjt" in name:
                    score += 10
            if "language" in state.role_keywords:
                if item.category == "language" or "svar" in name:
                    score += 30

            if "stakeholder" in state.full_history_text or "communication" in state.full_history_text or "collaborate" in state.full_history_text:
                if "opq" in name or "gsa" in name or "sjt" in name:
                    score += 10

            if score > 0:
                scored.append((score, item))

        scored.sort(key=lambda pair: (-pair[0], pair[1].name))
        recommendations = []
        for score, item in scored:
            if score > 0:
                recommendations.append(
                    Recommendation(name=item.name, url=item.url, test_type=item.test_type)
                )

        if not recommendations:
            for item in self.catalog[:3]:
                recommendations.append(
                    Recommendation(name=item.name, url=item.url, test_type=item.test_type)
                )

        return recommendations[:10]

    def _build_recommendation_reply(
        self,
        state: AgentState,
        recommendations: list[Recommendation],
    ) -> str:
        count = len(recommendations)
        roles = []
        if "java" in state.role_keywords: roles.append("Java development")
        if "python" in state.role_keywords: roles.append("Python development")
        if "frontend" in state.role_keywords: roles.append("Frontend development")
        if "backend" in state.role_keywords: roles.append("Backend development")
        if "full stack" in state.role_keywords: roles.append("Full Stack development")
        if "devops" in state.role_keywords: roles.append("DevOps")
        if "data" in state.role_keywords: roles.append("Data engineering")
        if "customer service" in state.role_keywords: roles.append("Customer Service")
        if "sales" in state.role_keywords: roles.append("Sales")
        if "leadership" in state.role_keywords: roles.append("Leadership/Management")
        if "language" in state.role_keywords: roles.append("Language proficiency")

        role_str = " & ".join(roles) if roles else "your specified role"

        details = []
        if state.wants_personality: details.append("personality")
        if state.wants_cognitive: details.append("cognitive ability")
        if state.wants_behavioral: details.append("behavioral/SJT")
        if state.wants_coding: details.append("coding skills")
        if state.wants_technical: details.append("technical skills")
        if state.wants_language: details.append("language evaluation")

        constraint_str = ""
        if details:
            constraint_str = " to evaluate " + ", ".join(details)

        return (
            f"Based on the conversation history, here are {count} SHL assessments matching {role_str}{constraint_str}. "
            f"I have prioritized matching test types, role-specific capabilities, and stakeholder or seniority needs."
        )

    def _compare(self, raw_left: str, raw_right: str) -> str:
        left = self._resolve_item(raw_left)
        right = self._resolve_item(raw_right)
        if not left or not right:
            return (
                "I could not confidently match both assessment names to the SHL catalog. "
                "Please try using names like OPQ, GSA, MQ, SJT, SVAR, or their full catalog titles."
            )

        reply = (
            f"Here is a comparison between {left.name} and {right.name} based on the SHL catalog:\n\n"
            f"1. **{left.name}** ({self._label_for_type(left.test_type)}):\n"
            f"   - **Focus**: {left.summary}\n"
            f"   - **Details**: {left.description}\n"
            f"   - **Category**: {left.category.title()}\n\n"
            f"2. **{right.name}** ({self._label_for_type(right.test_type)}):\n"
            f"   - **Focus**: {right.summary}\n"
            f"   - **Details**: {right.description}\n"
            f"   - **Category**: {right.category.title()}\n\n"
            f"**Key Differences**:\n"
        )

        differences = []
        if left.test_type != right.test_type:
            differences.append(
                f"- **Assessment Type**: {left.name} is {self._label_for_type(left.test_type)}, "
                f"whereas {right.name} is {self._label_for_type(right.test_type)}."
            )
        else:
            differences.append(
                f"- **Assessment Type**: Both are {self._label_for_type(left.test_type)}s."
            )

        if left.category != right.category:
            differences.append(
                f"- **Category**: {left.name} is classified under '{left.category}', "
                f"while {right.name} is under '{right.category}'."
            )

        differences.append(
            f"- **Application**: {left.name} focuses on {left.summary.lower()} "
            f"Specifically: {left.description} "
            f"Meanwhile, {right.name} is designed for {right.summary.lower()} "
            f"Specifically: {right.description}"
        )

        reply += "\n".join(differences)
        return reply

    def _describe_single(self, raw_name: str) -> str:
        item = self._resolve_item(raw_name)
        if not item:
            return (
                f"I could not find an assessment matching '{raw_name}' in the SHL catalog. "
                "Please check the name or try options like OPQ, GSA, MQ, SJT, SVAR, or Cognitive Assessments."
            )
        return (
            f"**{item.name}** ({self._label_for_type(item.test_type)}):\n"
            f"- **Focus**: {item.summary}\n"
            f"- **Description**: {item.description}\n"
            f"- **Catalog URL**: {item.url}"
        )

    def _resolve_item(self, raw_name: str) -> CatalogItem | None:
        key = raw_name.strip().lower()
        if key in self.catalog_by_alias:
            return self.catalog_by_alias[key]
        options = list(self.catalog_by_alias.keys())
        matches = get_close_matches(key, options, n=1, cutoff=0.6)
        if matches:
            return self.catalog_by_alias[matches[0]]
        return None

    def _build_alias_map(self, catalog: list[CatalogItem]) -> dict[str, CatalogItem]:
        aliases: dict[str, CatalogItem] = {}
        for item in catalog:
            aliases[item.name.lower()] = item
            for alias in re.findall(r"\b[A-Z]{2,}\b", item.name):
                aliases[alias.lower()] = item
            short_name = item.name.lower().replace("shl ", "")
            aliases[short_name] = item

            # Strip parenthesized part
            clean_name = re.sub(r"\(.*?\)", "", item.name.lower()).strip()
            aliases[clean_name] = item
            clean_short = clean_name.replace("shl ", "")
            aliases[clean_short] = item

        aliases["opq"] = next(item for item in catalog if "OPQ" in item.name)
        aliases["mq"] = next(item for item in catalog if "Motivation Questionnaire" in item.name)
        aliases["gsa"] = next(item for item in catalog if "GSA" in item.name)
        aliases["sjt"] = next(item for item in catalog if "SJT" in item.name)
        aliases["rjp"] = next(item for item in catalog if "RJP" in item.name)
        aliases["svar"] = next(item for item in catalog if item.name == "SVAR")
        return aliases

    def _extract_compare_pair(self, text: str) -> tuple[str, str] | None:
        patterns = [
            r"difference between ([\w\s()/-]+?) and ([\w\s()/-]+)",
            r"compare ([\w\s()/-]+?) and ([\w\s()/-]+)",
            r"compare ([\w\s()/-]+?) vs ([\w\s()/-]+)",
            r"([\w\s()/-]+?)\s+vs\s+([\w\s()/-]+)",
            r"how does ([\w\s()/-]+?) differ from ([\w\s()/-]+)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                left = match.group(1).strip()
                right = match.group(2).strip()
                # filter out non-nouns/short junk
                if len(left) >= 2 and len(right) >= 2:
                    return left, right
        return None

    def _extract_single_inquiry(self, text: str) -> str | None:
        patterns = [
            r"\bwhat is (?:an\s+|the\s+|a\s+)?([\w\s()-]+)\b",
            r"\btell me about (?:an\s+|the\s+|a\s+)?([\w\s()-]+)\b",
            r"\bexplain (?:an\s+|the\s+|a\s+)?([\w\s()-]+)\b",
            r"\bdetails on (?:an\s+|the\s+|a\s+)?([\w\s()-]+)\b",
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                candidate = match.group(1).strip()
                if " vs " not in candidate and " difference " not in candidate:
                    return candidate
        return None

    def _important_tokens(self, text: str) -> set[str]:
        tokens = {
            token
            for token in re.findall(r"[a-z0-9+/.-]+", text.lower())
            if len(token) > 2 and token not in {"with", "that", "this", "have", "need", "role"}
        }
        return tokens

    def _label_for_type(self, test_type: str) -> str:
        return {
            "P": "a personality-oriented assessment",
            "B": "a behavioral assessment",
            "C": "a cognitive assessment",
            "S": "a skills or simulation assessment",
            "A": "an assessment-center style offering",
        }.get(test_type, "an SHL assessment")

    def _matches_any(self, text: str, patterns: list[str]) -> bool:
        return any(re.search(pattern, text) for pattern in patterns)

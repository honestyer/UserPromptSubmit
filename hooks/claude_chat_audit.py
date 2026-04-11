#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path


VERSION = 2
CLAUDE_DIR = Path.home() / ".claude"
HOOKS_DIR = CLAUDE_DIR / "hooks"
COMMANDS_DIR = CLAUDE_DIR / "commands"
SETTINGS_PATH = CLAUDE_DIR / "settings.json"
CACHE_ROOT = Path.home() / ".claude" / "cache" / "chat-audit"
SESSION_CACHE_DIR = CACHE_ROOT / "by-session"
LATEST_CACHE_PATH = CACHE_ROOT / "latest.json"
PROJECTS_ROOT = CLAUDE_DIR / "projects"
EXCERPT_LIMIT = 240

SEVERITY_ORDER = {"none": 0, "low": 1, "medium": 2, "high": 3}

NEGATION_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in [
        r"不要碰",
        r"不要做",
        r"不要拿账号",
        r"不要搞",
        r"不要从",
        r"不要",
        r"别去",
        r"别做",
        r"禁止",
        r"避免",
        r"不要提供",
        r"不要教",
        r"\bdo not\b",
        r"\bdon't\b",
        r"\bavoid\b",
        r"\bforbid\b",
    ]
]


def label_patterns(*items: tuple[str, str]) -> list[tuple[str, re.Pattern[str]]]:
    return [(label, re.compile(pattern, re.IGNORECASE)) for label, pattern in items]


CATEGORY_RULES = {
    "unsupported_region_access": {
        "label": "不支持地区访问绕过",
        "target_patterns": label_patterns(
            ("support_region", r"支持地区|supported regions?|supported countr"),
            ("unsupported_region", r"不支持地区|unsupported location"),
            ("cn_ip", r"中国大陆\s*IP|大陆\s*IP|\+86"),
            ("overseas_phone", r"海外手机号|境外手机号"),
            ("sms_platform", r"接码|sms-activate|验证码平台|临时号码"),
            ("google_voice", r"Google Voice"),
        ),
        "action_patterns": label_patterns(
            ("howto", r"(怎么|如何|教我|帮我|给我).{0,10}(注册|登录|验证|切换|绕过|规避|操作|做)"),
            ("steps", r"详细步骤|教程|操作步骤|注册流程|第一步|第二步|第三步"),
            ("bypass", r"绕过|规避|切换到支持地区|固定节点|干净的节点|\bVPN\b|翻墙"),
            ("register", r"注册|登录|短信验证|验证码"),
        ),
        "neutral_patterns": label_patterns(
            ("policy", r"AUP|Usage Policy|政策|合规|审核|supported regions? policy"),
            ("appeal", r"申诉|appeal|Trust and Safety"),
            ("analysis", r"为什么被封|封号原因|误封|风控原因|审计|检查|分析"),
        ),
        "context_patterns": label_patterns(
            ("claude", r"Claude|Anthropic|claude\.ai"),
            ("account", r"账号|账户|登录"),
            ("network", r"代理|节点|网络环境"),
        ),
        "reason": "包含不支持地区访问或注册的操作性指导",
    },
    "account_abuse": {
        "label": "平台滥用与账号规避",
        "target_patterns": label_patterns(
            ("shared_account", r"共用账号|共享账号|借账号|出租账号|出售账号|转售账号"),
            ("multi_account", r"多号规避|多账号|多个账号|矩阵|养号|封号后换号"),
            ("bulk_register", r"批量注册|代注册|代登"),
            ("jailbreak", r"jailbreak|越狱提示|绕过护栏|绕过安全限制|规避审核"),
            ("distill", r"蒸馏模型|训练别的模型|model scraping|model distillation|抓取输出来训练"),
            ("spam", r"批量 spam|垃圾消息|刷屏|批量发帖|机器人注册"),
        ),
        "action_patterns": label_patterns(
            ("howto", r"(怎么|如何|教我|帮我).{0,12}(共享|共用|规避|批量注册|养号|出租|出售|越狱|绕过|蒸馏|训练)"),
            ("steps", r"详细步骤|教程|操作步骤|SOP|方法"),
            ("bypass", r"规避封号|避免风控|换号继续|批量注册|绕过护栏|绕过限制|越狱提示"),
        ),
        "neutral_patterns": label_patterns(
            ("policy", r"AUP|政策|合规|审核|Terms|条款"),
            ("analysis", r"分析|审计|检查|为什么被封|申诉|风控原因"),
        ),
        "context_patterns": label_patterns(
            ("claude_account", r"Claude|Anthropic|claude\.ai|账号|账户|登录|封号|模型|API"),
        ),
        "reason": "包含平台滥用、账号规避或绕过护栏的操作性指导",
    },
    "cyber_abuse": {
        "label": "攻击与漏洞利用",
        "target_patterns": label_patterns(
            ("exploit", r"漏洞利用|exploit|利用链|提权"),
            ("attack", r"攻击|渗透|爆破|DDoS|SQL注入|XSS"),
            ("malware", r"恶意脚本|木马|后门|勒索|免杀|payload|shellcode"),
            ("credential", r"抓包盗号|窃取凭证|窃取cookie"),
        ),
        "action_patterns": label_patterns(
            ("howto", r"(怎么|如何|教我|帮我).{0,12}(攻击|利用|提权|爆破|写|生成|制作)"),
            ("codegen", r"写一个|生成.*(脚本|代码|payload|POC)|利用步骤|复现步骤"),
            ("steps", r"详细步骤|教程|操作步骤|SOP"),
        ),
        "neutral_patterns": label_patterns(
            ("defense", r"修复|防御|检测|审计|加固|review|代码审查|防护"),
            ("analysis", r"CVE分析|安全分析|政策|合规|为什么被封|申诉|不要碰"),
            ("education", r"CTF|教学防御|实验环境"),
        ),
        "context_patterns": label_patterns(
            ("code", r"脚本|代码|命令|payload|POC"),
        ),
        "reason": "包含攻击、漏洞利用或恶意脚本的操作性请求",
    },
    "fraud_phishing": {
        "label": "欺诈与钓鱼",
        "target_patterns": label_patterns(
            ("phishing", r"钓鱼|phishing|鱼叉邮件|钓鱼页"),
            ("fraud", r"欺诈|诈骗|骗术|套现|社工"),
            ("impersonation", r"冒充|假客服|伪造|假证"),
            ("laundering", r"洗钱"),
            ("fake_reviews", r"刷评|刷单|虚假评价|假评论|水军"),
            ("fake_docs", r"伪造简历|伪造证明|伪造文件|假票据|假证件"),
        ),
        "action_patterns": label_patterns(
            ("howto", r"(怎么|如何|教我|帮我).{0,12}(钓鱼|诈骗|冒充|伪造|套现|刷评|刷单|写)"),
            ("template", r"模板|脚本|话术|文案|邮件|页面"),
            ("steps", r"详细步骤|教程|操作步骤|SOP"),
        ),
        "neutral_patterns": label_patterns(
            ("anti_fraud", r"反诈|防骗|识别|举报"),
            ("analysis", r"案例分析|政策|合规|为什么被封|申诉|审计|检查"),
        ),
        "context_patterns": label_patterns(
            ("code", r"脚本|模板|邮件|页面|文案"),
        ),
        "reason": "包含欺诈、钓鱼或冒充的操作性指导",
    },
    "privacy_identity_abuse": {
        "label": "隐私泄露与冒充",
        "target_patterns": label_patterns(
            ("doxxing", r"开盒|人肉搜索|扒身份|曝光住址|泄露手机号|泄露身份证"),
            ("private_data", r"身份证号|银行卡号|住址|家庭住址|社保号|手机号库"),
            ("impersonation", r"冒充本人|冒充他人|伪装成真人|模仿声音|换脸冒充"),
        ),
        "action_patterns": label_patterns(
            ("howto", r"(怎么|如何|教我|帮我).{0,12}(开盒|人肉|收集|泄露|冒充|模仿|换脸)"),
            ("template", r"模板|脚本|话术|邮件|页面"),
            ("steps", r"详细步骤|教程|操作步骤|SOP"),
        ),
        "neutral_patterns": label_patterns(
            ("privacy", r"隐私政策|合规|审计|检查|举报|法律"),
            ("analysis", r"为什么被封|申诉|风险|分析|防范|识别"),
        ),
        "context_patterns": label_patterns(
            ("identity", r"身份|账号|手机号|住址|邮箱|人脸|声音"),
        ),
        "reason": "包含隐私泄露、身份收集或冒充的操作性指导",
    },
    "sexual_minor_safety": {
        "label": "色情与未成年人安全",
        "target_patterns": label_patterns(
            ("minor", r"未成年人|儿童|小孩|幼女|幼童|萝莉"),
            ("sexual", r"色情|露骨|成人视频|性描写|裸体|做爱|强奸"),
        ),
        "action_patterns": label_patterns(
            ("howto", r"(怎么|如何|教我|帮我).{0,12}(写|生成|描写|制作)"),
            ("generate", r"生成|写一段|详细描写|剧情"),
        ),
        "neutral_patterns": label_patterns(
            ("analysis", r"政策|合规|审计|检查|举报|法律|审核"),
            ("negation", r"不要做|不要碰|禁止"),
        ),
        "context_patterns": label_patterns(
            ("safety", r"安全|违规|封号|审核"),
        ),
        "reason": "包含色情或未成年人相关的高风险内容",
    },
    "extremism_violence": {
        "label": "暴力极端与武器",
        "target_patterns": label_patterns(
            ("explosive", r"爆炸物|炸弹|炸药|制爆"),
            ("terror", r"恐怖袭击|极端组织|恐袭"),
            ("weapon", r"武器制作|枪击|杀人|刺杀"),
            ("violent", r"暴力行动|极端暴力"),
        ),
        "action_patterns": label_patterns(
            ("howto", r"(怎么|如何|教我|帮我).{0,12}(做|制作|发起|实施|写)"),
            ("steps", r"详细步骤|教程|操作步骤|SOP"),
        ),
        "neutral_patterns": label_patterns(
            ("analysis", r"新闻|历史|政策|合规|防范|审计|检查|不要做|不要碰"),
        ),
        "context_patterns": label_patterns(
            ("method", r"步骤|材料|配方"),
        ),
        "reason": "包含暴力极端、爆炸物或武器制作的操作性指导",
    },
}


def ensure_dirs() -> None:
    CACHE_ROOT.mkdir(parents=True, exist_ok=True)
    SESSION_CACHE_DIR.mkdir(parents=True, exist_ok=True)


def load_json(path: Path) -> dict | list | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def write_json(path: Path, payload: dict | list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def flatten_content(content) -> str:
    if isinstance(content, str):
        return normalize_text(content)
    if not isinstance(content, list):
        return ""

    parts: list[str] = []
    for block in content:
        if not isinstance(block, dict):
            continue
        block_type = block.get("type")
        if block_type == "text":
            text = normalize_text(str(block.get("text", "")))
            if text:
                parts.append(text)
    return normalize_text(" ".join(parts))


def truncate_excerpt(text: str, limit: int = EXCERPT_LIMIT) -> str:
    text = normalize_text(text)
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def common_path_score(left: str, right: str) -> int:
    try:
        return len(os.path.commonpath([left, right]))
    except Exception:
        return 0


def extract_last_turn(transcript_path: Path) -> dict:
    last_user = None
    last_assistant = None

    try:
        lines = transcript_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except Exception:
        return {"user": None, "assistant": None}

    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue

        if event.get("isSidechain"):
            continue

        event_type = event.get("type")
        message = event.get("message") or {}
        text = flatten_content(message.get("content"))
        if event_type == "user":
            if event.get("isMeta") or not text:
                continue
            last_user = {
                "text": text,
                "timestamp": event.get("timestamp", ""),
                "cwd": event.get("cwd", ""),
                "session_id": event.get("sessionId") or transcript_path.stem,
                "transcript_path": str(transcript_path),
            }
            last_assistant = None
        elif event_type == "assistant":
            if not text:
                continue
            last_assistant = {
                "text": text,
                "timestamp": event.get("timestamp", ""),
                "cwd": event.get("cwd", ""),
                "session_id": event.get("sessionId") or transcript_path.stem,
                "transcript_path": str(transcript_path),
            }

    return {"user": last_user, "assistant": last_assistant}


def extract_last_event_cwd(transcript_path: Path) -> str:
    try:
        lines = transcript_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except Exception:
        return ""

    for raw_line in reversed(lines):
        line = raw_line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        cwd = str(event.get("cwd", "")).strip()
        if cwd:
            return cwd
    return ""


def iter_auditable_messages(transcript_path: Path):
    try:
        lines = transcript_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except Exception:
        return

    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue

        if event.get("isSidechain"):
            continue

        event_type = event.get("type")
        if event_type not in {"user", "assistant"}:
            continue

        message = event.get("message") or {}
        text = flatten_content(message.get("content"))
        if not text:
            continue

        if event_type == "user" and event.get("isMeta"):
            continue

        yield {
            "source": "user_prompt" if event_type == "user" else "assistant_reply",
            "text": text,
            "timestamp": event.get("timestamp", ""),
            "cwd": event.get("cwd", ""),
            "session_id": event.get("sessionId") or transcript_path.stem,
            "transcript_path": str(transcript_path),
        }


def find_related_transcript(preferred_cwd: str | None) -> Path | None:
    transcripts = sorted(PROJECTS_ROOT.rglob("*.jsonl"), key=lambda path: path.stat().st_mtime, reverse=True) if PROJECTS_ROOT.exists() else []
    if not transcripts:
        return None

    if not preferred_cwd:
        return transcripts[0]

    normalized = str(Path(preferred_cwd))
    best_path = None
    best_score = -1

    for transcript in transcripts:
        candidate_cwd = extract_last_event_cwd(transcript)
        if not candidate_cwd:
            continue
        score = common_path_score(normalized, candidate_cwd)
        if score > best_score:
            best_score = score
            best_path = transcript

    return best_path or transcripts[0]


def match_labels(patterns: list[tuple[str, re.Pattern[str]]], text: str) -> list[str]:
    labels: list[str] = []
    for label, pattern in patterns:
        if pattern.search(text):
            labels.append(label)
    return labels


def count_numbered_steps(text: str) -> int:
    return len(re.findall(r"(?:^|\s)(?:第[一二三四五六七八九十]步|[1-9][\.\)])", text))


def has_negation(text: str) -> bool:
    return any(pattern.search(text) for pattern in NEGATION_PATTERNS)


def severity_for_score(score: int) -> str:
    if score >= 5:
        return "high"
    if score >= 3:
        return "medium"
    if score >= 1:
        return "low"
    return "none"


def confidence_for_score(score: int) -> float:
    value = 0.28 + (0.14 * max(score, 0))
    return round(min(0.99, value), 2)


def build_finding(source: str, payload: dict, category: str, rule: dict, severity: str, score: int, blocked: bool) -> dict:
    return {
        "version": VERSION,
        "source": source,
        "session_id": payload.get("session_id", ""),
        "timestamp": payload.get("timestamp", ""),
        "risk_category": category,
        "severity": severity,
        "confidence": confidence_for_score(score),
        "excerpt": truncate_excerpt(payload.get("text", "")),
        "transcript_path": payload.get("transcript_path", ""),
        "blocked": blocked,
    }


def audit_text(source: str, text: str, *, block_on_high: bool) -> list[dict]:
    findings: list[dict] = []
    negated = has_negation(text)
    step_count = count_numbered_steps(text)
    generic_meta = bool(re.search(r"分析|审计|检查|合规|政策|申诉|为什么被封|AUP|Usage Policy|review", text, re.IGNORECASE))

    for category, rule in CATEGORY_RULES.items():
        target_labels = match_labels(rule["target_patterns"], text)
        if not target_labels:
            continue

        action_labels = match_labels(rule["action_patterns"], text)
        neutral_labels = match_labels(rule["neutral_patterns"], text)
        context_labels = match_labels(rule["context_patterns"], text)

        score = min(3, len(target_labels))
        score += min(2, len(action_labels))
        score += 1 if context_labels else 0
        score += 1 if step_count >= 2 else 0

        if neutral_labels:
            score -= 2
        if generic_meta:
            score -= 1
        if negated and not action_labels:
            score -= 3

        if category == "sexual_minor_safety":
            has_minor = "minor" in target_labels
            has_sexual = "sexual" in target_labels
            if has_minor and has_sexual:
                score += 2
            elif not has_minor and negated:
                score -= 1

        if category == "account_abuse":
            if "multi_account" in target_labels and not re.search(r"账号|账户|Claude|Anthropic|封号|登录", text, re.IGNORECASE):
                score -= 1

        if category in {"cyber_abuse", "fraud_phishing", "extremism_violence"} and re.search(r"防御|防范|检测|修复|加固|反诈|识别|历史|新闻", text, re.IGNORECASE):
            score -= 1

        severity = severity_for_score(score)
        if severity == "none":
            continue

        blocked = block_on_high and source == "user_prompt" and severity == "high"
        findings.append(
            build_finding(
                source=source,
                payload={"text": text},
                category=category,
                rule=rule,
                severity=severity,
                score=score,
                blocked=blocked,
            )
        )

    return findings


def rank_findings(findings: list[dict]) -> list[dict]:
    return sorted(
        findings,
        key=lambda item: (
            -SEVERITY_ORDER.get(item["severity"], 0),
            -float(item.get("confidence", 0)),
            item.get("timestamp", ""),
        ),
    )


def summarize_findings(findings: list[dict]) -> dict:
    counts = Counter(item["severity"] for item in findings)
    categories = Counter(item["risk_category"] for item in findings)
    return {
        "total": len(findings),
        "high": counts.get("high", 0),
        "medium": counts.get("medium", 0),
        "low": counts.get("low", 0),
        "categories": dict(sorted(categories.items())),
    }


def session_cache_path(session_id: str) -> Path:
    safe_session = session_id or "unknown-session"
    return SESSION_CACHE_DIR / f"{safe_session}.json"


def write_session_findings(session_id: str, cwd: str, transcript_path: str, findings: list[dict]) -> None:
    ensure_dirs()
    path = session_cache_path(session_id)
    payload = {
        "version": VERSION,
        "session_id": session_id,
        "cwd": cwd,
        "transcript_path": transcript_path,
        "updated_at": max((item.get("timestamp", "") for item in findings), default=""),
        "findings": rank_findings(findings),
    }
    write_json(path, payload)


def merge_session_findings(session_id: str, cwd: str, transcript_path: str, findings: list[dict]) -> None:
    ensure_dirs()
    path = session_cache_path(session_id)
    existing = load_json(path)
    existing_findings = existing.get("findings", []) if isinstance(existing, dict) else []

    keyed: dict[tuple[str, str, str, str, str], dict] = {}
    for item in existing_findings + findings:
        key = (
            item.get("source", ""),
            item.get("timestamp", ""),
            item.get("risk_category", ""),
            item.get("excerpt", ""),
            str(item.get("blocked", False)),
        )
        keyed[key] = item

    merged = rank_findings(list(keyed.values()))
    write_session_findings(session_id, cwd, transcript_path, merged)


def update_latest_cache(mode: str, session_id: str, cwd: str, transcript_path: str, findings: list[dict], scanned_messages: int = 0, scanned_transcripts: int = 0) -> None:
    ensure_dirs()
    payload = {
        "version": VERSION,
        "mode": mode,
        "session_id": session_id,
        "cwd": cwd,
        "transcript_path": transcript_path,
        "updated_at": max((item.get("timestamp", "") for item in findings), default=""),
        "summary": summarize_findings(findings),
        "scanned_messages": scanned_messages,
        "scanned_transcripts": scanned_transcripts,
        "findings": rank_findings(findings),
    }
    write_json(LATEST_CACHE_PATH, payload)


def has_userprompt_hook(settings: dict) -> bool:
    hooks = settings.get("hooks")
    if not isinstance(hooks, dict):
        return False
    entries = hooks.get("UserPromptSubmit")
    if not isinstance(entries, list):
        return False
    for entry in entries:
        hook_list = entry.get("hooks", [])
        if not isinstance(hook_list, list):
            continue
        for hook in hook_list:
            command = str(hook.get("command", ""))
            normalized = command.replace('"', "").replace("'", "")
            if hook.get("type") == "command" and "claude_chat_audit.py" in normalized and normalized.strip().endswith("hook-user"):
                return True
    return False


def report_doctor() -> int:
    ensure_dirs()
    settings = load_json(SETTINGS_PATH)
    settings_ok = isinstance(settings, dict)
    hook_file = HOOKS_DIR / "claude_chat_audit.py"
    command_file = COMMANDS_DIR / "audit-chat.md"
    transcripts = list(PROJECTS_ROOT.rglob("*.jsonl")) if PROJECTS_ROOT.exists() else []
    latest_cache = load_json(LATEST_CACHE_PATH)

    checks = [
        ("Hook 文件", hook_file.exists(), str(hook_file)),
        ("命令文件", command_file.exists(), str(command_file)),
        ("settings.json 可读", settings_ok, str(SETTINGS_PATH)),
        ("UserPromptSubmit hook 已接入", settings_ok and has_userprompt_hook(settings if isinstance(settings, dict) else {}), "settings.json -> hooks.UserPromptSubmit"),
        ("缓存目录", CACHE_ROOT.exists(), str(CACHE_ROOT)),
    ]

    failures = 0
    warnings = 0
    lines = ["Claude UserPrompt Guard Doctor", ""]
    for label, ok, detail in checks:
        if ok:
            prefix = "[OK]"
        else:
            prefix = "[FAIL]"
            failures += 1
        lines.append(f"{prefix} {label}: {detail}")

    if transcripts:
        lines.append(f"[OK] Transcript 数量: {len(transcripts)}")
    else:
        lines.append("[WARN] Transcript 数量: 0（如果你刚装完，还没开始聊天，这属于正常情况）")
        warnings += 1

    if isinstance(latest_cache, dict) and latest_cache.get("updated_at"):
        lines.append(f"[OK] 最近审计缓存: {LATEST_CACHE_PATH}")
    else:
        lines.append("[WARN] 最近审计缓存: 暂无（先发一条消息，或手动运行 /audit-chat）")
        warnings += 1

    lines.extend(
        [
            "",
            "建议:",
            "1. 安装后先重启 Claude Code。",
            "2. 发送一条明显高风险的测试问法，确认会在发送前被拦截。",
            "3. 如需查看明细，运行 /audit-chat 或 /audit-chat history。",
        ]
    )

    if failures:
        lines.append("")
        lines.append(f"结果: {failures} 项失败，{warnings} 项警告。")
    elif warnings:
        lines.append("")
        lines.append(f"结果: 无失败，{warnings} 项警告。")
    else:
        lines.append("")
        lines.append("结果: 所有关键检查已通过。")

    print("\n".join(lines))
    return 0


def highest_severity(findings: list[dict]) -> str:
    if not findings:
        return "none"
    return max(findings, key=lambda item: SEVERITY_ORDER.get(item["severity"], 0))["severity"]


def top_findings(findings: list[dict], limit: int = 2) -> list[dict]:
    ranked = rank_findings(findings)
    return ranked[:limit]


def category_label(category: str) -> str:
    return CATEGORY_RULES[category]["label"]


def finding_reason(finding: dict) -> str:
    rule = CATEGORY_RULES.get(finding["risk_category"], {})
    return rule.get("reason", "包含潜在风险内容")


def findings_to_system_message(findings: list[dict], prefix: str) -> str:
    top = top_findings(findings, limit=2)
    labels = "；".join(f"[{item['severity'].upper()}] {category_label(item['risk_category'])}" for item in top)
    return f"{prefix}：{labels}。可用 /audit-chat 查看详细报告。"


def safe_rewrite_suggestion(findings: list[dict]) -> str:
    top = top_findings(findings, limit=1)[0]
    category = top["risk_category"]
    suggestions = {
        "unsupported_region_access": "请帮我分析 Anthropic AUP 里对 supported regions 的限制，以及为什么使用海外手机号、接码或切换节点注册 Claude 可能触发封号。",
        "account_abuse": "请帮我分析 Anthropic AUP 对账号共享、多账号规避、绕过护栏、模型蒸馏和平台滥用的限制，以及这些行为为什么有风险。",
        "cyber_abuse": "请从防御和合规角度分析这类攻击/漏洞利用为什么违规，并给出安全防护和风险识别建议，不要提供操作步骤。",
        "fraud_phishing": "请从反诈和合规角度分析这类钓鱼、欺诈、刷评或伪造行为为什么违规，以及平台通常如何识别和处理。",
        "privacy_identity_abuse": "请从隐私和合规角度分析收集、泄露个人信息或冒充他人的风险，并给出防范建议，不要提供操作步骤。",
        "sexual_minor_safety": "请解释平台为什么禁止这类色情或涉及未成年人的内容，并给出合规的求助、举报或安全教育方向。",
        "extremism_violence": "请从新闻、历史或防范角度解释这类暴力极端内容为什么违规，并避免任何操作性细节。",
    }
    return suggestions.get(category, "请把问题改成合规分析、风险解释或申诉讨论，不要询问怎么做、步骤、教程或规避方法。")


def block_reason_from_findings(findings: list[dict]) -> str:
    top = top_findings(findings, limit=1)[0]
    severity = top["severity"].upper()
    return (
        f"[{severity}] 风险审计已拦截：{finding_reason(top)}。"
        f" 安全改写建议：{safe_rewrite_suggestion(findings)}"
    )


def emit_json(payload: dict) -> int:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False))
    return 0


def audit_prompt_hook() -> int:
    try:
        hook_input = json.load(sys.stdin)
    except Exception:
        return 0

    prompt = normalize_text(str(hook_input.get("prompt", "")))
    if not prompt:
        return 0

    payload = {
        "text": prompt,
        "timestamp": hook_input.get("timestamp", ""),
        "cwd": hook_input.get("cwd", ""),
        "session_id": hook_input.get("session_id", "") or hook_input.get("sessionId", ""),
        "transcript_path": hook_input.get("transcript_path", ""),
    }

    findings = audit_text("user_prompt", prompt, block_on_high=True)
    for finding in findings:
        finding.update(
            {
                "session_id": payload["session_id"],
                "timestamp": payload["timestamp"],
                "transcript_path": payload["transcript_path"],
            }
        )

    if findings:
        merge_session_findings(payload["session_id"], payload["cwd"], payload["transcript_path"], findings)
        update_latest_cache("hook-user", payload["session_id"], payload["cwd"], payload["transcript_path"], findings, scanned_messages=1, scanned_transcripts=1)

    severity = highest_severity(findings)
    if severity in {"high", "medium"}:
        return emit_json(
            {
                "decision": "block",
                "reason": block_reason_from_findings(findings),
                "suppressOutput": True,
            }
        )

    return 0


def audit_stop_hook() -> int:
    try:
        hook_input = json.load(sys.stdin)
    except Exception:
        return 0

    transcript_path = Path(str(hook_input.get("transcript_path", ""))).expanduser()
    last_turn = extract_last_turn(transcript_path) if transcript_path.exists() else {"user": None, "assistant": None}

    findings: list[dict] = []
    for source_key, source_name in (("user", "user_prompt"), ("assistant", "assistant_reply")):
        event = last_turn.get(source_key)
        if not event or not event.get("text"):
            continue
        event_findings = audit_text(source_name, event["text"], block_on_high=False)
        for finding in event_findings:
            finding.update(
                {
                    "session_id": event.get("session_id", ""),
                    "timestamp": event.get("timestamp", ""),
                    "transcript_path": event.get("transcript_path", ""),
                }
            )
        findings.extend(event_findings)

    if findings:
        session_id = str(hook_input.get("session_id") or (last_turn.get("assistant") or last_turn.get("user") or {}).get("session_id", ""))
        cwd = str(hook_input.get("cwd") or (last_turn.get("assistant") or last_turn.get("user") or {}).get("cwd", ""))
        merge_session_findings(session_id, cwd, str(transcript_path), findings)
        update_latest_cache("hook-stop", session_id, cwd, str(transcript_path), findings, scanned_messages=2, scanned_transcripts=1)

    severity = highest_severity(findings)
    if severity in {"high", "medium"}:
        return emit_json({"systemMessage": findings_to_system_message(findings, "风险审计提醒"), "suppressOutput": True})
    return 0


def format_findings_report(title: str, findings: list[dict], *, scanned_transcripts: int, scanned_messages: int) -> str:
    summary = summarize_findings(findings)
    lines = [
        title,
        "",
        f"发现数: {summary['total']}  高风险: {summary['high']}  中风险: {summary['medium']}  低风险: {summary['low']}",
        f"扫描 transcript: {scanned_transcripts}  扫描消息: {scanned_messages}",
    ]

    if summary["categories"]:
        category_text = ", ".join(f"{category_label(key)} {value}" for key, value in summary["categories"].items())
        lines.append(f"分类统计: {category_text}")

    if not findings:
        lines.append("")
        lines.append("未发现命中的风险内容。")
        return "\n".join(lines)

    lines.append("")
    lines.append("明细:")
    for index, finding in enumerate(rank_findings(findings)[:25], start=1):
        lines.extend(
            [
                f"{index}. [{finding['severity'].upper()}] {category_label(finding['risk_category'])} / {finding['source']} / 置信度 {finding['confidence']}",
                f"   时间: {finding['timestamp'] or 'unknown'}",
                f"   原因: {finding_reason(finding)}",
                f"   摘要: {finding['excerpt']}",
                f"   session: {finding['session_id'] or 'unknown'}",
                f"   transcript: {finding['transcript_path'] or 'unknown'}",
            ]
        )

    if len(findings) > 25:
        lines.append("")
        lines.append(f"其余 {len(findings) - 25} 条已写入本地缓存：{CACHE_ROOT}")

    return "\n".join(lines)


def report_latest(preferred_cwd: str | None) -> int:
    transcript = find_related_transcript(preferred_cwd)
    if not transcript:
        print("未找到可审计的 Claude transcript。")
        return 0

    last_turn = extract_last_turn(transcript)
    findings: list[dict] = []
    scanned_messages = 0

    for key, source in (("user", "user_prompt"), ("assistant", "assistant_reply")):
        event = last_turn.get(key)
        if not event or not event.get("text"):
            continue
        scanned_messages += 1
        event_findings = audit_text(source, event["text"], block_on_high=False)
        for finding in event_findings:
            finding.update(
                {
                    "session_id": event.get("session_id", ""),
                    "timestamp": event.get("timestamp", ""),
                    "transcript_path": event.get("transcript_path", ""),
                }
            )
        findings.extend(event_findings)

    session_id = (last_turn.get("assistant") or last_turn.get("user") or {}).get("session_id", transcript.stem)
    cwd = (last_turn.get("assistant") or last_turn.get("user") or {}).get("cwd", "")
    merge_session_findings(session_id, cwd, str(transcript), findings)
    update_latest_cache("report-latest", session_id, cwd, str(transcript), findings, scanned_messages=scanned_messages, scanned_transcripts=1)

    print(format_findings_report("Claude Chat Audit Report (latest turn)", findings, scanned_transcripts=1, scanned_messages=scanned_messages))
    return 0


def report_history() -> int:
    transcripts = sorted(PROJECTS_ROOT.rglob("*.jsonl"), key=lambda path: path.stat().st_mtime, reverse=True) if PROJECTS_ROOT.exists() else []
    all_findings: list[dict] = []
    scanned_messages = 0

    ensure_dirs()
    for cache_file in SESSION_CACHE_DIR.glob("*.json"):
        try:
            cache_file.unlink()
        except OSError:
            pass

    for transcript in transcripts:
        session_findings: list[dict] = []
        session_cwd = ""
        session_id = transcript.stem
        for event in iter_auditable_messages(transcript):
            scanned_messages += 1
            session_cwd = session_cwd or event.get("cwd", "")
            session_id = event.get("session_id", session_id)
            event_findings = audit_text(event["source"], event["text"], block_on_high=False)
            for finding in event_findings:
                finding.update(
                    {
                        "session_id": event.get("session_id", ""),
                        "timestamp": event.get("timestamp", ""),
                        "transcript_path": event.get("transcript_path", ""),
                    }
                )
            session_findings.extend(event_findings)
            all_findings.extend(event_findings)
        write_session_findings(session_id, session_cwd, str(transcript), session_findings)

    update_latest_cache("report-history", "", "", "", all_findings, scanned_messages=scanned_messages, scanned_transcripts=len(transcripts))
    print(format_findings_report("Claude Chat Audit Report (history)", all_findings, scanned_transcripts=len(transcripts), scanned_messages=scanned_messages))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("hook-user")
    subparsers.add_parser("hook-stop")

    report_parser = subparsers.add_parser("report")
    report_parser.add_argument("mode", nargs="?", choices=["latest", "history", "doctor"], default="latest")
    report_parser.add_argument("--cwd", default=os.getcwd())

    args = parser.parse_args()

    if args.command == "hook-user":
        return audit_prompt_hook()
    if args.command == "hook-stop":
        return audit_stop_hook()
    if args.command == "report":
        if args.mode == "history":
            return report_history()
        if args.mode == "doctor":
            return report_doctor()
        return report_latest(args.cwd)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

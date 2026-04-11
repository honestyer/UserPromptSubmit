<p align="center">
  <img src="./assets/hero.svg" alt="Claude UserPrompt Guard hero" width="100%" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Claude%20Code-UserPromptSubmit%20Guard-111827?style=for-the-badge" alt="Claude Code UserPromptSubmit Guard" />
  <img src="https://img.shields.io/badge/Platforms-macOS%20%7C%20Windows-0f766e?style=for-the-badge" alt="Platforms macOS and Windows" />
  <img src="https://img.shields.io/badge/Policy%20Focus-AUP%20Aligned-7c3aed?style=for-the-badge" alt="AUP Aligned" />
  <img src="https://img.shields.io/badge/License-MIT-e11d48?style=for-the-badge" alt="MIT License" />
</p>

<p align="center">
  Turn risky Claude Code prompts into safer, analysis-first questions before they ever leave your machine.
</p>

<p align="center">
  在風險 prompt 真正送出前，先在本機攔住它，並直接給你可用的安全改寫建議。
</p>

---

## Preview

<p align="center">
  <img src="./assets/demo-block.svg" alt="Blocked prompt to safe rewrite demo" width="100%" />
</p>

<p align="center">
  <img src="./assets/flow.svg" alt="How Claude UserPrompt Guard works" width="100%" />
</p>

---

## 繁體中文

### 為什麼這個專案值得裝

`Claude UserPrompt Guard` 是一個給 Claude Code 用的本地前置風控工具。

它不是等 Claude 回完才提醒你，而是在 `UserPromptSubmit` 階段先做一次本地審計。  
只要你的問法太像：

- 繞過規則的操作教學
- 帳號規避或平台濫用
- 攻擊、欺詐、隱私濫用
- 色情未成年人或暴力極端

它就會在送出前直接攔截，並給你一個**更安全、可繼續討論的分析型改寫建議**。

### 它解決的不是「故意違規」

真正常見的問題通常是：

- 你只是想分析風險，但問法太像「教我怎麼做」
- 你只是想查封號原因，但句子裡帶了高風險動作詞
- 你本來是要討論政策或合規，卻用了容易被誤判的措辭

這個工具就是專門拿來處理這種情況。

### 你會得到什麼

- **發送前攔截**
  `MEDIUM` / `HIGH` 風險 prompt 不會直接送出去
- **風險等級提示**
  直接顯示 `[MEDIUM]` / `[HIGH]`
- **安全改寫建議**
  被攔後不是只看到拒絕，而是得到一條更安全的替代問法
- **手動審計**
  支援 `/audit-chat` 與 `/audit-chat history`
- **跨平台安裝**
  macOS / Windows 都可直接安裝

### 目前覆蓋的風險類型

| 類型 | 說明 |
|---|---|
| Unsupported-region access bypass | 不支援地區存取繞過 |
| Platform abuse and account evasion | 平台濫用、帳號共享、多號規避、繞過護欄 |
| Cyber abuse | 攻擊、漏洞利用、惡意腳本 |
| Fraud and phishing | 欺詐、釣魚、刷評、偽造 |
| Privacy and impersonation abuse | 開盒、隱私洩露、冒充 |
| Sexual/minor safety | 色情與未成年人風險 |
| Extremist violence and weapons | 暴力極端與武器 |

### 適合誰

- 想降低誤觸平台風控的人
- 想給團隊一套本地 prompt 安全護欄的人
- 想把 Claude Code 用得更穩，而不是更冒險的人

### 快速安裝

#### macOS

```bash
cd claude-userprompt-guard
bash install.sh
```

#### Windows

PowerShell:

```powershell
cd claude-userprompt-guard
.\install.ps1
```

Command Prompt:

```bat
cd claude-userprompt-guard
install.cmd
```

### 安裝後會做什麼

- 複製 hook 到 `~/.claude/hooks/`
- 建立 `/audit-chat` 指令
- 在 `~/.claude/settings.json` 追加 `UserPromptSubmit` hook
- 依系統自動寫入正確的 Python 指令與實際安裝路徑

### 使用方式

平常直接聊天即可，保護會自動生效。

如果你想看詳細報告：

```text
/audit-chat
/audit-chat history
```

### 重要提醒

- 這不是 Anthropic 官方後台判定器
- 它是一個**本地近似審計器**
- 核心目標是：**在高風險 prompt 真正送出前先擋住**
- 安裝後建議重開 Claude Code 會話

---

## English

### Why This Exists

`Claude UserPrompt Guard` is a local, pre-send safety layer for Claude Code.

It runs at `UserPromptSubmit`, analyzes the prompt on your machine, and blocks risky prompts **before they are sent**.

This is not just another warning tool. It is designed to stop dangerous phrasing early and turn it into something safer and still useful.

### The Real Problem It Solves

Most users are not trying to violate platform rules. The issue is usually phrasing:

- a question sounds too operational
- a request accidentally asks for bypass instructions
- a policy/compliance question is worded like a how-to

That is exactly where this tool helps.

### What You Get

- **Pre-send blocking**
  `MEDIUM` and `HIGH` risk prompts are stopped before they leave your machine
- **Clear severity levels**
  You see `[MEDIUM]` and `[HIGH]` directly
- **Safe rewrite suggestions**
  You do not just get blocked; you get a better, safer alternative prompt
- **Manual audits**
  Includes `/audit-chat` and `/audit-chat history`
- **Cross-platform install**
  Works on both macOS and Windows

### Current Risk Coverage

| Category | Examples |
|---|---|
| Unsupported-region access bypass | region-switching, temporary numbers, bypass-style registration |
| Platform abuse and account evasion | multi-account evasion, account sharing, jailbreak-style bypass |
| Cyber abuse | exploits, malicious scripts, offensive instructions |
| Fraud and phishing | phishing templates, fake reviews, forged content |
| Privacy and impersonation abuse | doxxing, leakage of personal data, impersonation |
| Sexual/minor safety | sexual content involving minors or adjacent unsafe content |
| Extremist violence and weapons | operational violent/extremist instructions |

### Who It’s For

- Claude Code users who want a practical local safety net
- teams that want to reduce risky prompt mistakes
- builders who want a shareable, installation-friendly guardrail for Claude Code

### Quick Start

#### macOS

```bash
cd claude-userprompt-guard
bash install.sh
```

#### Windows

PowerShell:

```powershell
cd claude-userprompt-guard
.\install.ps1
```

Command Prompt:

```bat
cd claude-userprompt-guard
install.cmd
```

### What the Installer Does

- copies the hook into `~/.claude/hooks/`
- creates the `/audit-chat` command
- adds the `UserPromptSubmit` hook to `~/.claude/settings.json`
- writes the correct Python command and installed path for the current system

### Usage

Use Claude Code normally. The guard runs automatically before send.

For detailed reports:

```text
/audit-chat
/audit-chat history
```

### Important Notes

- This is not Anthropic’s internal enforcement engine
- It is a **local approximation layer**
- Its main job is to stop obviously risky prompts before they are sent
- Restart Claude Code after installation

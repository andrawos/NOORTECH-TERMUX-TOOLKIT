
# GitHub Code Review Skill

> **AI-Powered Code Review**: Deploy specialized review agents to perform comprehensive, intelligent code reviews that go beyond traditional static analysis.

## 🎯 Quick Start

### Simple Review
```bash
# Read PR context (read-only)
gh pr view 123 --json files,title,body

# Read PR diff (read-only)
gh pr diff 123
```

### Complete Review Workflow
```bash
# Get PR context with gh CLI
PR_DATA=$(gh pr view 123 --json files,additions,deletions,title,body)
PR_DIFF=$(gh pr diff 123)

# Inspect PR context for review (read-only)
gh pr view 123 --json files --jq '.files[] | {path, additions, deletions}'
```


## 📚 Table of Contents

<details>
<summary><strong>Core Features</strong></summary>

- [Multi-Agent Review System](#multi-agent-review-system)
- [Specialized Review Agents](#specialized-review-agents)
- [PR-Based Swarm Management](#pr-based-swarm-management)
- [Automated Workflows](#automated-workflows)
- [Quality Gates & Checks](#quality-gates--checks)

</details>

<details>
<summary><strong>Review Agents</strong></summary>

- [Security Review Agent](#security-review-agent)
- [Performance Review Agent](#performance-review-agent)
- [Architecture Review Agent](#architecture-review-agent)
- [Style & Convention Agent](#style--convention-agent)
- [Accessibility Agent](#accessibility-agent)

</details>

<details>
<summary><strong>Advanced Features</strong></summary>

- [Context-Aware Reviews](#context-aware-reviews)
- [Learning from History](#learning-from-history)
- [Cross-PR Analysis](#cross-pr-analysis)
- [Custom Review Agents](#custom-review-agents)

</details>

<details>
<summary><strong>Integration & Automation</strong></summary>

- [CI/CD Integration](#cicd-integration)
- [Webhook Handlers](#webhook-handlers)
- [PR Comment Commands](#pr-comment-commands)
- [Automated Fixes](#automated-fixes)

</details>


## 🚀 Core Features

### Multi-Agent Review System

Deploy specialized AI agents for comprehensive code review:

```bash
# Gather PR context with GitHub CLI (read-only)
PR_DATA=$(gh pr view 123 --json files,additions,deletions,title,body)
PR_DIFF=$(gh pr diff 123)

# List changed files for area-by-area review (read-only)
gh pr view 123 --json files --jq '.files[].path'
```

**Benefits:**
- ✅ Parallel review by specialized agents
- ✅ Comprehensive coverage across multiple domains
- ✅ Faster review cycles with coordinated analysis
- ✅ Consistent quality standards enforcement


## 🤖 Specialized Review Agents

### Security Review Agent

**Focus:** Identify security vulnerabilities and suggest fixes

```bash
# Get changed files from PR (read-only)
CHANGED_FILES=$(gh pr view 123 --json files --jq '.files[].path')

# Get the diff for a security-focused pass (read-only)
PR_DIFF=$(gh pr diff 123)

# Flag common secret/permission patterns locally (no PR writes)
echo "$PR_DIFF" | grep -inE "(api[_-]?key|secret|password|token|BEGIN (RSA|OPENSSH) PRIVATE KEY)" \
  || echo "No obvious security-sensitive patterns found"
```

<details>
<summary><strong>Security Checks Performed</strong></summary>

```javascript
{
  "checks": [
    "SQL injection vulnerabilities",
    "XSS attack vectors",
    "Authentication bypasses",
    "Authorization flaws",
    "Cryptographic weaknesses",
    "Dependency vulnerabilities",
    "Secret exposure",
    "CORS misconfigurations"
  ],
  "actions": [
    "Block PR on critical issues",
    "Suggest secure alternatives",
    "Add security test cases",
    "Update security documentation"
  ]
}
```

</details>

<details>
<summary><strong>Comment Template: Security Issue</strong></summary>

```markdown
🔒 **Security Issue: [Type]**

**Severity**: 🔴 Critical / 🟡 High / 🟢 Low

**Description**:
[Clear explanation of the security issue]

**Impact**:
[Potential consequences if not addressed]

**Suggested Fix**:
```language
[Code example of the fix]
```

**References**:
- [OWASP Guide](link)
- [Security Best Practices](link)
```

</details>


### Performance Review Agent

**Focus:** Analyze performance impact and optimization opportunities

```bash
# Review performance-sensitive changes (read-only)
gh pr view 123 --json files,additions,deletions
gh pr diff 123
```

<details>
<summary><strong>Performance Metrics Analyzed</strong></summary>

```javascript
{
  "metrics": [
    "Algorithm complexity (Big O analysis)",
    "Database query efficiency",
    "Memory allocation patterns",
    "Cache utilization",
    "Network request optimization",
    "Bundle size impact",
    "Render performance"
  ],
  "benchmarks": [
    "Compare with baseline",
    "Load test simulations",
    "Memory leak detection",
    "Bottleneck identification"
  ]
}
```

</details>


### Architecture Review Agent

**Focus:** Evaluate design patterns and architectural decisions

```bash
# Review architectural impact (read-only)
gh pr view 123 --json files --jq '.files[].path'
gh pr diff 123
```

<details>
<summary><strong>Architecture Analysis</strong></summary>

```javascript
{
  "patterns": [
    "Design pattern adherence",
    "SOLID principles",
    "DRY violations",
    "Separation of concerns",
    "Dependency injection",
    "Layer violations",
    "Circular dependencies"
  ],
  "metrics": [
    "Coupling metrics",
    "Cohesion scores",
    "Complexity measures",
    "Maintainability index"
  ]
}
```

</details>


### Style & Convention Agent

**Focus:** Enforce coding standards and best practices

```bash
# Review style/convention issues (read-only; fixes stay manual)
gh pr diff 123 --color never | grep -nE " +$" || echo "No trailing whitespace found"
```

<details>
<summary><strong>Style Checks</strong></summary>

```javascript
{
  "checks": [
    "Code formatting",
    "Naming conventions",
    "Documentation standards",
    "Comment quality",
    "Test coverage",
    "Error handling patterns",
    "Logging standards"
  ],
  "auto-fix": [
    "Formatting issues",
    "Import organization",
    "Trailing whitespace",
    "Simple naming issues"
  ]
}
```

</details>


## 🔄 PR-Based Swarm Management

### Create Swarm from PR

```bash
# Read PR description, labels and files (read-only)
gh pr view 123 --json body,title,labels,files

# Read PR author and assignees (read-only)
gh pr view 123 --json body,labels,author,assignees
```

### Label-Based Agent Assignment

Map PR labels to specialized agents:

```json
{
  "label-mapping": {
    "bug": ["debugger", "tester"],
    "feature": ["architect", "coder", "tester"],
    "refactor": ["analyst", "coder"],
    "docs": ["researcher", "writer"],
    "performance": ["analyst", "optimizer"],
    "security": ["security", "authentication", "audit"]
  }
}
```

### Topology Selection by PR Size

```bash
# Gauge PR size to plan review depth (read-only)
# Small PR (< 100 lines): quick single pass
# Medium PR (100-500 lines): file-by-file pass
# Large PR (> 500 lines): commit-by-commit pass
gh pr view 123 --json additions,deletions,commits
```


## 🎬 PR Comment Commands

Execute swarm commands directly from PR comments:

```markdown
<!-- In PR comment -->
/swarm init mesh 6
/swarm spawn coder "Implement authentication"
/swarm spawn tester "Write unit tests"
/swarm status
/swarm review --agents security,performance
```

<details>
<summary><strong>Webhook Handler for Comment Commands</strong></summary>

```javascript
// webhook-handler.js — read-only: log PR context, no writes, no shell execution
const { createServer } = require('http');
const { execFile } = require('child_process');

createServer((req, res) => {
  if (req.url === '/github-webhook') {
    const event = JSON.parse(body);

    if (event.action === 'opened' && event.pull_request) {
      const pr = String(event.pull_request.number);
      execFile('gh', ['pr', 'view', pr, '--json', 'files,title,body']);
      execFile('gh', ['pr', 'diff', pr]);
    }

    res.writeHead(200);
    res.end('OK');
  }
}).listen(3000);
```

</details>


## ⚙️ Review Configuration

### Configuration File

```yaml
# .github/review-swarm.yml
version: 1
review:
  auto-trigger: true
  required-agents:
    - security
    - performance
    - style
  optional-agents:
    - architecture
    - accessibility
    - i18n

  thresholds:
    security: block      # Block merge on security issues
    performance: warn    # Warn on performance issues
    style: suggest       # Suggest style improvements

  rules:
    security:
      - no-eval
      - no-hardcoded-secrets
      - proper-auth-checks
      - validate-input
    performance:
      - no-n-plus-one
      - efficient-queries
      - proper-caching
      - optimize-loops
    architecture:
      - max-coupling: 5
      - min-cohesion: 0.7
      - follow-patterns
      - avoid-circular-deps
```

### Custom Review Triggers

```javascript
{
  "triggers": {
    "high-risk-files": {
      "paths": ["**/auth/**", "**/payment/**", "**/admin/**"],
      "agents": ["security", "architecture"],
      "depth": "comprehensive",
      "require-approval": true
    },
    "performance-critical": {
      "paths": ["**/api/**", "**/database/**", "**/cache/**"],
      "agents": ["performance", "database"],
      "benchmarks": true,
      "regression-threshold": "5%"
    },
    "ui-changes": {
      "paths": ["**/components/**", "**/styles/**", "**/pages/**"],
      "agents": ["accessibility", "style", "i18n"],
      "visual-tests": true,
      "responsive-check": true
    }
  }
}
```


## 🤖 Automated Workflows

### Auto-Review on PR Creation

```yaml
# .github/workflows/auto-review.yml
name: Automated Code Review
on:
  pull_request:
    types: [opened, synchronize]
  issue_comment:
    types: [created]

jobs:
  swarm-review:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Setup GitHub CLI
        run: echo "${{ secrets.GITHUB_TOKEN }}" | gh auth login --with-token

      - name: Review PR Context
        run: |
          # Get PR context with gh CLI (read-only)
          PR_NUM=${{ github.event.pull_request.number }}
          PR_DATA=$(gh pr view $PR_NUM --json files,title,body,labels)
          PR_DIFF=$(gh pr diff $PR_NUM)

          # Log review summary to job output (local logging, no PR writes)
          echo "$PR_DATA" | jq '{title, labels: [.labels[].name], changed_files: (.files | length)}'
          echo "Diff lines: $(echo "$PR_DIFF" | wc -l)"
```


## 💬 Intelligent Comment Generation

### Generate Contextual Review Comments

```bash
# Get PR diff with context (read-only)
PR_DIFF=$(gh pr diff 123 --color never)
PR_FILES=$(gh pr view 123 --json files)

# Draft review comments locally instead of posting them (read-only)
echo "$PR_FILES" | jq -r '.[] | "\(.path): +\(.additions) -\(.deletions)"' \
  | tee draft-review-comments.txt
```

### Batch Comment Management

```bash
# Summarize existing review comments (read-only)
gh pr view 123 --json reviews,comments \
  --jq '{reviews: (.reviews | length), comments: (.comments | length)}'
```


## 🚪 Quality Gates & Checks

### Status Checks

```yaml
# Required status checks in branch protection
protection_rules:
  required_status_checks:
    strict: true
    contexts:
      - "review-swarm/security"
      - "review-swarm/performance"
      - "review-swarm/architecture"
      - "review-swarm/tests"
```

### Define Quality Gates

```bash
# Read quality-gate status for the PR (read-only)
gh pr view 123 --json reviewDecision,mergeStateStatus,statusCheckRollup
```

### Track Review Metrics

```bash
# Monitor review effectiveness locally (read-only + local file logging)
gh pr view 123 --json number,title,reviewDecision,reviews,createdAt,updatedAt \
  >> .claude/review-metrics.jsonl
```


## 🎓 Advanced Features

### Context-Aware Reviews

Analyze PRs with full project context:

```bash
# Review with comprehensive context (read-only)
gh pr view 123 --json files,body,labels,commits
gh pr diff 123
```

### Learning from History

Train review agents on your codebase patterns:

```bash
# Learn from past reviews (read-only)
gh pr view 123 --json reviews --jq '.reviews[] | {author: .author.login, state: .state}'

# Compare the current diff against the target branch (read-only)
gh pr diff 123
```

### Cross-PR Analysis

Coordinate reviews across related pull requests:

```bash
# Analyze related PRs together (read-only)
for pr in 123 124 125; do
  gh pr view "$pr" --json title,files >> "pr-$pr-context.json"
  gh pr diff "$pr" > "pr-$pr.diff"
done
```

### Multi-PR Swarm Coordination

```bash
# Review related PRs side by side (read-only)
for pr in 123 124 125; do
  echo "=== PR $pr ==="
  gh pr view "$pr" --json title,files
done
```


## 🛠️ Custom Review Agents

### Create Custom Agent

```javascript
// custom-review-agent.js
class CustomReviewAgent {
  constructor(config) {
    this.config = config;
    this.rules = config.rules || [];
  }

  async review(pr) {
    const issues = [];

    // Custom logic: Check for TODO comments in production code
    if (await this.checkTodoComments(pr)) {
      issues.push({
        severity: 'warning',
        file: pr.file,
        line: pr.line,
        message: 'TODO comment found in production code',
        suggestion: 'Resolve TODO or create issue to track it'
      });
    }

    // Custom logic: Verify API versioning
    if (await this.checkApiVersioning(pr)) {
      issues.push({
        severity: 'error',
        file: pr.file,
        line: pr.line,
        message: 'API endpoint missing versioning',
        suggestion: 'Add /v1/, /v2/ prefix to API routes'
      });
    }

    return issues;
  }

  async checkTodoComments(pr) {
    // Implementation
    const todoRegex = /\/\/\s*TODO|\/\*\s*TODO/gi;
    return todoRegex.test(pr.diff);
  }

  async checkApiVersioning(pr) {
    // Implementation
    const apiRegex = /app\.(get|post|put|delete)\(['"]\/api\/(?!v\d+)/;
    return apiRegex.test(pr.diff);
  }
}

module.exports = CustomReviewAgent;
```

### Register Custom Agent

```bash
# Syntax-check the custom review agent locally (read-only)
node --check ./custom-review-agent.js && echo "custom-review-agent OK"
```


## 🔧 CI/CD Integration

### Integration with Build Pipeline

```yaml
# .github/workflows/build-and-review.yml
name: Build and Review
on: [pull_request]

jobs:
  build-and-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: npm install
      - run: npm test
      - run: npm run build

  pr-review:
    needs: build-and-test
    runs-on: ubuntu-latest
    steps:
      - name: Review PR Context
        run: |
          PR_NUM=${{ github.event.pull_request.number }}
          gh pr view $PR_NUM --json files,title,body
          gh pr diff $PR_NUM
```

### Automated PR Fixes

```bash
# Identify fixable issues without modifying the PR (read-only)
gh pr diff 123 | grep -nE "(console\.log|TODO|FIXME|debugger)" \
  || echo "No quick-fix issues found"
```

### Progress Updates to PR

```bash
# Check review progress locally (read-only)
gh pr view 123 --json reviewDecision,reviews,statusCheckRollup \
  --jq '{reviewDecision, reviews: (.reviews | length), checks: (.statusCheckRollup | length)}'
```


## 📋 Complete Workflow Examples

### Example 1: Security-Critical PR

```bash
# Review authentication system changes (read-only)
gh pr view 456 --json files,title,body,labels
gh pr diff 456
```

### Example 2: Performance-Sensitive PR

```bash
# Review database optimization (read-only)
gh pr view 789 --json files,additions,deletions
gh pr diff 789
```

### Example 3: UI Component PR

```bash
# Review new component library (read-only)
gh pr view 321 --json files,labels
gh pr diff 321
```

### Example 4: Feature Development PR

```bash
# Review new feature implementation (read-only)
gh pr view 456 --json body,labels,files
gh pr diff 456
```

### Example 5: Bug Fix PR

```bash
# Review bug fix with debugging focus (read-only)
gh pr view 789 --json files,title,body
gh pr diff 789
```


## 📊 Monitoring & Analytics

### Review Dashboard

```bash
# Summarize PR state locally (read-only)
gh pr view 123 --json reviewDecision,reviews,statusCheckRollup
```

### Generate Review Reports

```bash
# Create a local review report (read-only + local file logging)
gh pr view 123 --json title,body,files,reviews > review-report.md
```

### PR Swarm Analytics

```bash
# Collect PR analytics locally (read-only + local file logging)
gh pr view 123 --json number,title,additions,deletions,commits,reviews \
  >> .claude/pr-metrics.jsonl
```

### Export to GitHub Insights

```bash
# Log metrics to a local file instead of external services (read-only + local logging)
gh pr view 123 --json number,additions,deletions,reviews >> .claude/review-metrics.jsonl
```


## 🔐 Security Considerations

### Best Practices

1. **Token Permissions**: Ensure GitHub tokens have minimal required scopes
2. **Command Validation**: Validate all PR comments before execution
3. **Rate Limiting**: Implement rate limits for PR operations
4. **Audit Trail**: Log all swarm operations for compliance
5. **Secret Management**: Never expose API keys in PR comments or logs

### Security Checklist

- [ ] GitHub token scoped to repository only
- [ ] Webhook signatures verified
- [ ] Command injection protection enabled
- [ ] Rate limiting configured
- [ ] Audit logging enabled
- [ ] Secrets scanning active
- [ ] Branch protection rules enforced


## 📚 Best Practices

### 1. Review Configuration
- ✅ Define clear review criteria upfront
- ✅ Set appropriate severity thresholds
- ✅ Configure agent specializations for your stack
- ✅ Establish override procedures for emergencies

### 2. Comment Quality
- ✅ Provide actionable, specific feedback
- ✅ Include code examples with suggestions
- ✅ Reference documentation and best practices
- ✅ Maintain respectful, constructive tone

### 3. Performance Optimization
- ✅ Cache analysis results to avoid redundant work
- ✅ Use incremental reviews for large PRs
- ✅ Enable parallel agent execution
- ✅ Batch comment operations efficiently

### 4. PR Templates

```markdown
<!-- .github/pull_request_template.md -->
## Swarm Configuration
- Topology: [mesh/hierarchical/ring/star]
- Max Agents: [number]
- Auto-spawn: [yes/no]
- Priority: [high/medium/low]

## Tasks for Swarm
- [ ] Task 1 description
- [ ] Task 2 description
- [ ] Task 3 description

## Review Focus Areas
- [ ] Security review
- [ ] Performance analysis
- [ ] Architecture validation
- [ ] Accessibility check
```

### 5. Auto-Merge When Ready

```bash
# Check merge readiness without merging (read-only)
gh pr view 123 --json reviewDecision,mergeable,mergeStateStatus

# Count reviews (read-only)
REVIEWS=$(gh pr view 123 --json reviews --jq '.reviews | length')
echo "Reviews: $REVIEWS"
```


## 🔗 Integration with Claude Code

### Workflow Pattern

1. **Claude Code** reads PR diff and context
2. **Swarm** coordinates review approach based on PR type
3. **Agents** work in parallel on different review aspects
4. **Progress** updates posted to PR automatically
5. **Final review** performed before marking ready

### Example: Complete PR Management

```javascript
[Single Message - Parallel Execution]:
  // Initialize coordination
  mcp__claude-flow__swarm_init { topology: "hierarchical", maxAgents: 5 }
  mcp__claude-flow__agent_spawn { agentType: "reviewer", name: "Senior Reviewer" }
  mcp__claude-flow__agent_spawn { agentType: "tester", name: "QA Engineer" }
  mcp__claude-flow__agent_spawn { agentType: "coordinator", name: "Merge Coordinator" }

  // Create and manage PR using gh CLI
  Bash("gh pr create --title 'Feature: Add authentication' --base main")
  Bash("gh pr view 54 --json files,diff")
  Bash("gh pr review 54 --approve --body 'LGTM after automated review'")

  // Execute tests and validation
  Bash("npm test")
  Bash("npm run lint")
  Bash("npm run build")

  // Track progress
  TodoWrite { todos: [
    { content: "Complete code review", status: "completed", activeForm: "Completing code review" },
    { content: "Run test suite", status: "completed", activeForm: "Running test suite" },
    { content: "Validate security", status: "completed", activeForm: "Validating security" },
    { content: "Merge when ready", status: "pending", activeForm: "Merging when ready" }
  ]}
```


## 🆘 Troubleshooting

### Common Issues

<details>
<summary><strong>Issue: Review agents not spawning</strong></summary>

**Solution:**
```bash
# Verify GitHub CLI authentication
gh auth status

# Re-read PR context
gh pr view 123 --json files,title
```

</details>

<details>
<summary><strong>Issue: Comments not posting to PR</strong></summary>

**Solution:**
```bash
# Verify GitHub token permissions
gh auth status

# Check API rate limits
gh api rate_limit

# Read existing review comments
gh pr view 123 --json reviews,comments
```

</details>

<details>
<summary><strong>Issue: Review taking too long</strong></summary>

**Solution:**
```bash
# Review a large PR file by file (read-only)
gh pr view 123 --json files --jq '.files[].path'

# Save the diff locally to review it in chunks
gh pr diff 123 > pr-123.diff
```

</details>


## 📖 Additional Resources

### Related Skills
- `github-pr-manager` - Comprehensive PR lifecycle management
- `github-workflow-automation` - Automate GitHub workflows
- `swarm-coordination` - Advanced swarm orchestration

### Documentation
- [GitHub CLI Documentation](https://cli.github.com/manual/)
- [RUV Swarm Guide](https://github.com/ruvnet/ruv-swarm)
- [Claude Flow Integration](https://github.com/ruvnet/claude-flow)

### Support
- GitHub Issues: Report bugs and request features
- Community: Join discussions and share experiences
- Examples: Browse example configurations and workflows


## 📄 License

This skill is part of the Claude Code Flow project and is licensed under the MIT License.


**Last Updated:** 2025-10-19
**Version:** 1.0.0
**Maintainer:** Claude Code Flow Team

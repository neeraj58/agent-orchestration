# Agent Orchestration System

Design an Agent Orchestration System, capable of running 100s of distinct agents concurrently on Kubernetes, where an agent is capable of running code, shell commands, tools (eg web search, custom tools), run cli commands. Agents should not be able to harm the platform, other agents or any customer's/tenant's data. Agents comprise different system prompts, tool sets, models, owners, roles, trust levels

## Functional Requirements

1) Users should be able to create/update/delete their agents, using a chat interface.
2) Users should be able to trigger their agent immediately or at a fixed schedule.
3) User agents should be able to call API Tools (HTTP calls to internal/external systems with tenant credentials) and execution tools (run python, node, bash, call CLIs such as gh, curl, git etc)
4) System should be auditable - Queries like give all commands run by agent X last Tuesday.

## Non Functional Requirements

1) Scale - ~1000 concurrent agent runs, ~10k tool calls/min at peak (design for 10x i.e 100k tool calls/min)
2) Agent run can be seconds, minutes or days waiting for a signal/approval from a human/external system.
3) Platform shared by multiple customers/tenants. Tenants should not be able to see each other's data, credentials, file system. Credentials/sensitive data should never enter model context.
4) Traffic can be bursty (eg 300 agent invocations suddenly)
5) Agent state should survive restarts
6) Observability - Agents can be monitored in real time on what they are doing and what that invocation has cost till now.
7) Every agent needs explicit granting of a tool before it can call that tool (tenants should not call each other's tools)
8) Every tool call should be attributable to an agent->tenant->user.

## Environment Constraints

1) Preference for the system is to be Kubernetes native. Justify if not going this way.
2) LLM Provider is external, rate limited and is the largest cost line. Need to be mindful of this.
3) Fair rate-limiting of resources among different tenants.

## Core Entities

| Name | Explanation |
|---|---|
| Tenant | Different Enterprises |
| User | Users, mapped to different enterprises |
| Agent Definition | An agent created by a user |
| Agent Request | A request for execution for that agent |
| Agent Execution | A real execution of an agent, upcoming, ongoing or completed |
| Tool | tools created by users |
| AgentToolGrant | Tools and Agent Mapping, ensuring Agents run tools explicitly granted to them |
| Roles | roles defined by different enterprises to enforce RBAC on agents |
| User Groups | Creating groups of users for easier RBAC management |

## API

### Creating Agents (out of scope for this design, it will be chat based and endpoints are indicative)

| Method | Endpoint | Description |
|---|---|---|
| POST | /v1/agents | Create a new agent definition (system prompt, model, allowed tool grants, RBAC/trust metadata) |
| GET | /v1/agents/{agent_id} | Fetch agent definition details and version |
| PATCH | /v1/agents/{agent_id} | Update an agent definition (creating a new version) |
| DELETE | /v1/agents/{agent_id} | Delete or archive an agent definition |

### Runs & Schedules

| Method | Endpoint | Description |
|---|---|---|
| POST | /v1/agents/{agent_id}/runs | Trigger an immediate or scheduled (run_at) agent execution |
| POST | /v1/agents/{agent_id}/schedules | Create a recurring schedule (e.g. cron) for an agent |
| GET | /v1/runs/{run_id} | Check live run status, current step, and accumulated cost/tokens |
| POST | /v1/runs/{run_id}/cancel | Cancel an active or waiting run (best effort) |

### Audit & Observability

| Method | Endpoint | Description |
|---|---|---|
| GET | /v1/audit/tool-calls | Query executed commands/API calls filtered by agent_id, tenant_id (from auth), user_id (from auth), start_time, and end_time |

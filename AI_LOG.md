# AI USAGE LOG

This log maintains a history of how AI was used in this project.

1) Used AI to finalize the requirements document. Discussed various functional and non-functional requirements, and used AI to arrange them into a coherent flow (`Requirements -> Entities -> APIs`). Took AI inputs and vetted each point myself before finalizing the requirements.

   - What I deliberately did without AI:

   - Wrote the functional and non-functional requirements first, without any AI involvement to ground the AI in real constraints, then used AI to review them with minimal changes.
   - Designed the core entities from my prior experience building a distributed job scheduler and RBAC schemas to move quickly through patterns I knew would work well for this project.

2) Finalized the High-Level Design and core architectural decisions. Used AI as a reviewer and to fill specific knowledge gaps: for agent scheduling, runtime, tool calling, and rate limiting, I relied primarily on my own experience, whereas for sandboxing decisions (ephemeral Kubernetes pods and kernel-level isolation), I incorporated AI recommendations to a greater extent.
   
   - Overrode AI within Design:

   - Rate-limiting algorithm across services: AI suggested a simple counter; overrode that with a token bucket to prevent traffic spikes at time interval edges.
   - Worker fleet topology: AI suggested splitting worker fleets by activity type (separate LLM and multiple tool call worker pools). Overrode this to keep two Temporal worker fleets, a KEDA autoscaled fleet for Activities (to prevent idle Activity workers) and a standard HPA scaled fleet for Agent Workflows (We will always have >= 1), to simplify resource optimization and simpler release cycles (any agent workflow changes).

3) Built the initial PoC for the Tool Gateway (`tool_gateway.py`) and
hardened container sandbox (`Dockerfile`) to validate policy enforcement
(`tenant -> agent -> tool`) and runtime isolation locally. Used AI to
create a basic FastAPI server and run a container using the Python Docker
SDK. Used AI to define what arguments were needed to harden the container
(no network calls in the initial version, read-only filesystem).

4) Finished and committed design to repository. Vetted and formatted using AI. Made sure to cover all important points mentioned in the requirements.
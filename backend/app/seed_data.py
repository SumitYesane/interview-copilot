SEED_QUESTIONS = [
    {
        "question": "How do you manage state in React applications",
        "category": "React",
        "difficulty": "medium",
        "short_answer": "I keep state as local as possible, lift it only when needed, and use a predictable split between component state, server state, and shared UI state.",
        "medium_answer": "My approach to React state management starts with simplicity. I use local component state for isolated interactions, lift state when multiple components need the same source of truth, and separate server state from client UI state so data fetching and rendering concerns stay clean. That keeps components easier to test and reason about.",
        "deep_answer": "I think about state in React by ownership and lifecycle. If the data only matters to one component, local state is usually the right answer. If siblings need it, I lift it to the nearest common parent or a focused context provider. For asynchronous data from the backend, I treat it differently from UI state because caching, loading, and invalidation matter. That separation helps avoid oversized global stores and keeps rendering behavior more predictable as the app grows.",
        "follow_up_questions": [
            "When would you use Context versus props?",
            "How do you prevent unnecessary rerenders?",
            "How do you handle server state differently?"
        ],
        "keywords": ["react", "state", "context", "props", "ui state", "server state", "frontend"],
        "topic": "react state management",
        "embedding_hint": "future-react-state"
    },
    {
        "question": "What is the Python GIL and when does it matter",
        "category": "Python",
        "difficulty": "medium",
        "short_answer": "The GIL is a lock that allows only one thread to execute Python bytecode at a time in CPython, so it mainly matters for CPU-bound multithreaded work.",
        "medium_answer": "In CPython, the Global Interpreter Lock means threads cannot run Python bytecode in true parallel on multiple cores. For I/O-bound work, threads can still be useful because they spend time waiting on external operations. For CPU-bound tasks, multiprocessing or native extensions are usually better choices.",
        "deep_answer": "The Python GIL matters because people often expect threads to speed up all workloads. In CPython, the interpreter uses the GIL to protect internal memory management, which means only one thread executes Python bytecode at a time. That makes CPU-bound multithreading less effective, but it does not make threads useless. For I/O-heavy workloads like network calls, threads can still improve responsiveness because the program spends much of its time waiting. When I need real parallelism for CPU-heavy tasks, I usually reach for multiprocessing, distributed workers, or libraries that release the GIL in native code.",
        "follow_up_questions": [
            "Why can threads still help I/O-bound tasks?",
            "How is multiprocessing different from multithreading?",
            "Do async and the GIL solve the same problem?"
        ],
        "keywords": ["python", "gil", "threads", "multiprocessing", "cpu bound", "io bound", "cpython"],
        "topic": "python concurrency",
        "embedding_hint": "future-python-gil"
    },
    {
        "question": "Walk me through your RAG project",
        "category": "Projects",
        "difficulty": "medium",
        "short_answer": "I built a retrieval-augmented generation system that ingests internal documents, indexes them by topic, and returns grounded answers with source-backed context for users.",
        "medium_answer": "My RAG project focused on making enterprise knowledge searchable and reliable. I created an ingestion pipeline for documents, chunked and tagged content by topic, and stored metadata for fast retrieval. At query time, the system retrieves the best matching passages, ranks them, and assembles a concise answer while preserving traceability to the source material.",
        "deep_answer": "The project solved a trust problem: users wanted fast answers without hallucinations. I designed the pipeline in stages: ingestion, cleanup, chunking, keyword extraction, retrieval, ranking, and response generation. I paid special attention to metadata quality, because filtering by document type and team improved relevance a lot. I also added evaluation around retrieval quality and latency, which helped us tune chunk size, caching, and ranking logic. The end result was a system that answered quickly, cited the right knowledge base entries, and reduced time spent manually searching across documents.",
        "follow_up_questions": [
            "How did you evaluate retrieval quality?",
            "What tradeoffs did you make in chunking strategy?",
            "How did you reduce hallucination risk?"
        ],
        "keywords": ["rag", "retrieval", "vector", "documents", "knowledge base", "search", "grounded answers"],
        "topic": "retrieval systems",
        "embedding_hint": "future-rag-project"
    },
    {
        "question": "Explain your AI data validation engine",
        "category": "Projects",
        "difficulty": "medium",
        "short_answer": "I built a validation engine that checks incoming data against business rules, schema expectations, and anomaly patterns so bad records are caught before they hit downstream systems.",
        "medium_answer": "The validation engine was designed to improve data quality and reduce manual review. I created a rules layer for schema checks, null handling, type enforcement, and business constraints, then added pattern-based validation for suspicious values and inconsistencies. We surfaced issues with clear reasons so operations teams could fix data quickly.",
        "deep_answer": "The main problem was unreliable input data causing expensive downstream failures. I structured the engine as a pipeline with parsing, normalization, validation, scoring, and reporting stages. The rules engine handled deterministic checks like required fields and threshold violations, while the anomaly layer flagged unusual combinations that passed schema validation but still looked wrong. I also built dashboards and logs so teams could see failure rates by source, which helped us focus fixes on the biggest quality problems and reduce repeated incidents.",
        "follow_up_questions": [
            "How did you define validation rules?",
            "What was the impact on downstream incidents?",
            "How did you handle false positives?"
        ],
        "keywords": ["validation", "data quality", "schema", "rules engine", "anomaly detection", "etl"],
        "topic": "data validation",
        "embedding_hint": "future-validation-engine"
    },
    {
        "question": "How did you improve API performance by 30–40%",
        "category": "FastAPI",
        "difficulty": "hard",
        "short_answer": "I profiled the slow endpoints, removed N+1 queries, improved caching, and optimized payload handling, which cut response time by roughly 30 to 40 percent.",
        "medium_answer": "I started with measurement, using logs and profiling to isolate the endpoints with the highest p95 latency. The biggest wins came from reducing unnecessary database round trips, batching related queries, trimming heavy response payloads, and introducing short-lived caching for repeated reads. Those changes collectively brought latency down by about 30 to 40 percent.",
        "deep_answer": "My approach was performance work as a sequence, not guesswork. First I added timing around request processing and database access so we could see where time was actually going. Then I fixed the biggest offenders: repeated ORM lookups, over-fetching columns, and avoidable serialization overhead. On high-traffic endpoints, I added caching where consistency requirements allowed it and improved pagination to stop returning more data than clients needed. After each change I compared p95 and throughput so we could separate real improvements from noise. That discipline helped us hit a sustainable 30 to 40 percent gain instead of a one-off benchmark win.",
        "follow_up_questions": [
            "How did you measure p95 latency?",
            "What changes gave the biggest improvement?",
            "How did you avoid stale cache issues?"
        ],
        "keywords": ["api", "performance", "latency", "caching", "n+1", "optimization", "p95"],
        "topic": "api optimization",
        "embedding_hint": "future-api-performance"
    },
    {
        "question": "How did you optimize SQL query from 60s to 12s",
        "category": "SQL",
        "difficulty": "hard",
        "short_answer": "I analyzed the execution plan, added the right indexes, reduced unnecessary joins, and pushed filtering earlier so the query dropped from around 60 seconds to 12 seconds.",
        "medium_answer": "The query was slow because it scanned too much data and joined large tables inefficiently. I reviewed the execution plan, identified full scans and expensive join paths, then added targeted indexes and rewrote the query to filter earlier. That reduced the working set dramatically and brought runtime down to about 12 seconds.",
        "deep_answer": "I treated the slowdown as a database diagnostics problem. The execution plan showed the query was reading far more rows than it actually needed, mostly because predicates were not supported by indexes and some joins happened before filtering. I introduced composite indexes around the most selective conditions, rewrote parts of the query to remove redundant work, and validated that the optimizer was choosing better join strategies afterward. I also checked the impact on write performance so the index changes stayed balanced. The improvement from 60 seconds to 12 came from reducing I/O and making the planner's job easier.",
        "follow_up_questions": [
            "Which indexes did you add and why?",
            "How did you verify the execution plan improved?",
            "Did the index changes affect writes?"
        ],
        "keywords": ["sql", "query optimization", "execution plan", "index", "joins", "database"],
        "topic": "sql tuning",
        "embedding_hint": "future-sql-optimization"
    },
    {
        "question": "Explain async vs sync in FastAPI",
        "category": "FastAPI",
        "difficulty": "medium",
        "short_answer": "Sync code blocks the worker while it runs, whereas async lets the server switch tasks while waiting on I/O like database or network calls.",
        "medium_answer": "In FastAPI, sync endpoints are fine for CPU-bound or simple code, but they block a worker thread during execution. Async endpoints are most useful when the work involves waiting on I/O, because the event loop can serve other requests during that wait. The important part is that the whole stack should support async to get the benefit.",
        "deep_answer": "The difference is mainly about concurrency behavior. A synchronous function runs line by line and holds onto execution resources until it finishes. An asynchronous function can pause at await points, which is valuable for database calls, HTTP requests, or file operations that spend time waiting. In FastAPI, async works best when your drivers and dependencies are also async; otherwise you can accidentally block the event loop and lose the advantage. I usually explain it as async helping you use waiting time productively, while sync is simpler and still valid when the workload does not involve much I/O.",
        "follow_up_questions": [
            "When should you avoid async?",
            "Can async help CPU-bound work?",
            "What happens if a blocking call runs in an async route?"
        ],
        "keywords": ["fastapi", "async", "sync", "event loop", "io-bound", "concurrency"],
        "topic": "fastapi concurrency",
        "embedding_hint": "future-fastapi-async"
    },
    {
        "question": "Tell me about yourself",
        "category": "HR",
        "difficulty": "easy",
        "short_answer": "I’m a software engineer focused on backend systems and product delivery, with experience building APIs, improving performance, and shipping practical AI-enabled tools.",
        "medium_answer": "I usually introduce myself as an engineer who enjoys building reliable products end to end. My recent work has centered on backend development with Python and FastAPI, database optimization, and internal tools that improve team efficiency. I like roles where I can combine system thinking with hands-on execution and measurable impact.",
        "deep_answer": "My background is in building software that solves operational and product problems in a measurable way. Over time I’ve worked on API platforms, data-heavy workflows, and AI-assisted internal tools, which taught me how to balance speed of delivery with reliability and maintainability. What I enjoy most is taking an ambiguous problem, turning it into a clean system, and then improving it through iteration using performance and user feedback. That mix of technical depth and product ownership is what I want to keep growing in my next role.",
        "follow_up_questions": [
            "What kind of roles are you targeting next?",
            "Which project best represents your strengths?",
            "What motivates you in your work?"
        ],
        "keywords": ["introduce", "yourself", "background", "experience", "career summary", "hr"],
        "topic": "self introduction",
        "embedding_hint": "future-hr-about-yourself"
    },
    {
        "question": "Why are you looking for a change",
        "category": "HR",
        "difficulty": "easy",
        "short_answer": "I’m looking for a role with stronger growth, broader ownership, and the chance to work on high-impact engineering problems with a focused team.",
        "medium_answer": "The main reason I’m exploring is growth. I want an environment where I can take on larger technical ownership, work on meaningful product challenges, and keep sharpening both system design and execution. I’m not running away from my current role; I’m moving toward a better fit for the next stage of my career.",
        "deep_answer": "I frame this as a forward-looking decision. I’ve learned a lot in my current environment, especially around delivery and problem solving, but I’m now looking for a place where the engineering challenges are broader and the ownership is deeper. I’m particularly motivated by teams that value speed, clarity, and high standards, because that is where I do my best work. So the change is really about finding stronger alignment between my experience so far and the kind of impact I want to make next.",
        "follow_up_questions": [
            "What are you looking for in your next team?",
            "How do you evaluate a good role fit?",
            "What kind of ownership motivates you most?"
        ],
        "keywords": ["change", "job switch", "motivation", "career move", "why leave", "hr"],
        "topic": "career transition",
        "embedding_hint": "future-hr-change"
    },
    {
        "question": "Explain JWT, refresh token rotation, and RBAC",
        "category": "System Design",
        "difficulty": "hard",
        "short_answer": "JWT is a signed access token, refresh token rotation replaces refresh tokens after each use, and RBAC controls what users can do based on roles.",
        "medium_answer": "JWTs are commonly used for short-lived access because they are compact and easy to validate. Refresh token rotation improves security by issuing a new refresh token every time one is exchanged, which helps detect token theft and limits replay risk. RBAC sits on top by mapping user roles to permissions so the API can enforce who can read, write, or administer resources.",
        "deep_answer": "I explain this as three layers of auth design. JWT access tokens carry claims and are typically short-lived so APIs can authorize requests efficiently. Refresh tokens are more sensitive because they can mint new access tokens, so rotation is important: whenever a refresh token is used successfully, the server invalidates it and returns a new one. That makes stolen tokens easier to detect because token reuse becomes a red flag. RBAC is the authorization layer, where users are assigned roles and each role maps to allowed actions. Together, the model gives you scalable authentication, safer session renewal, and clear permission boundaries across the system.",
        "follow_up_questions": [
            "Why should access tokens be short-lived?",
            "How do you detect refresh token reuse?",
            "When would RBAC not be enough?"
        ],
        "keywords": ["jwt", "refresh token", "rotation", "rbac", "auth", "authorization", "security"],
        "topic": "authentication and authorization",
        "embedding_hint": "future-auth-design"
    }
]

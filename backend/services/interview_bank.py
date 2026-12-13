"""Curated deterministic interview question bank across Technical, HR, Resume, and Career modes."""

from typing import Any

DIFFICULTY_LEVELS: tuple[str, ...] = ("beginner", "intermediate", "advanced")

TECHNICAL_TOPICS: tuple[str, ...] = (
    "Python",
    "Java",
    "SQL",
    "HTML",
    "CSS",
    "JavaScript",
    "React",
    "Django",
    "Flask",
    "Data Structures and Algorithms",
    "Machine Learning",
    "Artificial Intelligence",
    "Database Management Systems",
    "Operating Systems",
    "Computer Networks",
)

HR_TOPICS: tuple[str, ...] = (
    "Self-introduction",
    "Strengths and weaknesses",
    "Career goals",
    "Teamwork",
    "Leadership",
    "Problem-solving",
    "Project explanation",
    "Behavioral questions",
)

# Map common skill aliases cleanly onto TECHNICAL_TOPICS
SKILL_TO_TECH_TOPIC: dict[str, str] = {
    "python": "Python",
    "java": "Java",
    "sql": "SQL",
    "mysql": "Database Management Systems",
    "postgresql": "Database Management Systems",
    "dbms": "Database Management Systems",
    "html": "HTML",
    "html5": "HTML",
    "css": "CSS",
    "css3": "CSS",
    "javascript": "JavaScript",
    "typescript": "JavaScript",
    "react": "React",
    "django": "Django",
    "flask": "Flask",
    "data structures": "Data Structures and Algorithms",
    "algorithms": "Data Structures and Algorithms",
    "dsa": "Data Structures and Algorithms",
    "machine learning": "Machine Learning",
    "scikit-learn": "Machine Learning",
    "pandas": "Machine Learning",
    "deep learning": "Artificial Intelligence",
    "nlp": "Artificial Intelligence",
    "spacy": "Artificial Intelligence",
    "gemini api": "Artificial Intelligence",
    "operating systems": "Operating Systems",
    "linux": "Operating Systems",
    "computer networks": "Computer Networks",
    "network security": "Computer Networks",
    "rest apis": "Flask",
}


def _q(
    topic: str,
    difficulty: str,
    category: str,
    text: str,
    concepts: list[str],
    criteria: list[str],
) -> dict[str, Any]:
    return {
        "topic": topic,
        "difficulty": difficulty,
        "interview_category": category,
        "question_text": text,
        "expected_concepts": concepts,
        "evaluation_criteria": criteria,
    }


TECHNICAL_BANK: dict[str, dict[str, list[dict[str, Any]]]] = {
    "Python": {
        "beginner": [
            _q(
                "Python",
                "beginner",
                "Technical Interview",
                "What is the difference between a list, a tuple, and a dictionary in Python, and when would you choose each?",
                ["mutable", "immutable", "key-value", "hashable", "O(1) lookup"],
                ["Mutability differences", "Ordering and uniqueness guarantees", "Appropriate practical use cases"],
            ),
            _q(
                "Python",
                "beginner",
                "Technical Interview",
                "How do Python list comprehensions differ from standard for-loops, and when should you avoid overly complex comprehensions?",
                ["readability", "memory", "generator expression", "iterable", "side effects"],
                ["Syntax and concise transformation", "Readability tradeoffs", "Generator expression memory efficiency"],
            ),
        ],
        "intermediate": [
            _q(
                "Python",
                "intermediate",
                "Technical Interview",
                "Explain how Python decorators work under the hood and give a practical backend use case such as authentication or logging.",
                ["higher-order function", "closure", "wrapper", "functools.wraps", "callable"],
                ["Function wrapping mechanics", "Preserving metadata with functools.wraps", "Concrete engineering example"],
            ),
            _q(
                "Python",
                "intermediate",
                "Technical Interview",
                "What is the difference between shallow copy and deep copy in Python, and how can mutable default arguments cause bugs?",
                ["reference", "copy.copy", "copy.deepcopy", "nested objects", "function definition time"],
                ["Memory aliasing explanation", "Nested container mutation behavior", "Fixing mutable default arguments with None"],
            ),
        ],
        "advanced": [
            _q(
                "Python",
                "advanced",
                "Technical Interview",
                "Explain Python's Global Interpreter Lock (GIL) and how you would design CPU-bound versus I/O-bound concurrent workloads.",
                ["GIL", "multiprocessing", "threading", "asyncio", "reference counting"],
                ["Why the GIL exists", "Threads vs processes for CPU vs I/O work", "Async event loop scalability"],
            ),
        ],
    },
    "Java": {
        "beginner": [
            _q(
                "Java",
                "beginner",
                "Technical Interview",
                "Explain the four core principles of Object-Oriented Programming in Java with a short example for each.",
                ["encapsulation", "inheritance", "polymorphism", "abstraction", "interface"],
                ["Clear definition of all four pillars", "Compile-time vs runtime polymorphism", "Real example usage"],
            ),
        ],
        "intermediate": [
            _q(
                "Java",
                "intermediate",
                "Technical Interview",
                "How do HashMap and ConcurrentHashMap work internally in Java, and why must equals() and hashCode() stay consistent?",
                ["hashing", "buckets", "collisions", "equals", "thread safety"],
                ["Hash bucket resolution and treeification", "Contract between equals and hashCode", "Fine-grained synchronization"],
            ),
        ],
        "advanced": [
            _q(
                "Java",
                "advanced",
                "Technical Interview",
                "Describe JVM memory areas (Heap, Metaspace, Stack) and how modern garbage collectors like G1 or ZGC manage latency.",
                ["heap", "stack", "metaspace", "mark-sweep", "stop-the-world"],
                ["Thread-local vs shared memory spaces", "Generational GC phases", "Throughput vs pause-time tuning"],
            ),
        ],
    },
    "SQL": {
        "beginner": [
            _q(
                "SQL",
                "beginner",
                "Technical Interview",
                "Explain the differences between INNER JOIN, LEFT JOIN, and RIGHT JOIN, and when HAVING is required instead of WHERE.",
                ["matching rows", "null", "group by", "aggregate", "filtering"],
                ["Set semantics of each join", "Row-level WHERE vs post-aggregation HAVING", "Accurate handling of unmatched rows"],
            ),
        ],
        "intermediate": [
            _q(
                "SQL",
                "intermediate",
                "Technical Interview",
                "How do database indexes accelerate SELECT queries, and what write/storage tradeoffs should you evaluate before adding composite indexes?",
                ["B-tree", "leftmost prefix", "write overhead", "cardinality", "execution plan"],
                ["Index lookup mechanics", "Column order in composite indexes", "INSERT/UPDATE maintenance cost"],
            ),
        ],
        "advanced": [
            _q(
                "SQL",
                "advanced",
                "Technical Interview",
                "Compare SQL window functions (ROW_NUMBER, RANK, LAG) with GROUP BY aggregations, and describe how you debug a slow query using EXPLAIN.",
                ["partition by", "order by", "EXPLAIN", "full table scan", "index scan"],
                ["Preserving row granularity with window functions", "Reading EXPLAIN cost/rows/type", "Actionable query optimization steps"],
            ),
        ],
    },
    "HTML": {
        "beginner": [
            _q(
                "HTML",
                "beginner",
                "Technical Interview",
                "Why is semantic HTML important for accessibility and SEO compared to using generic <div> elements everywhere?",
                ["semantic", "accessibility", "screen reader", "landmarks", "SEO"],
                ["Specific tags like header, main, article, nav", "Screen reader navigation", "Keyboard and SEO benefits"],
            ),
        ],
        "intermediate": [
            _q(
                "HTML",
                "intermediate",
                "Technical Interview",
                "Explain how HTML form validation attributes, ARIA roles, and defer/async script attributes improve reliability and page load.",
                ["aria", "validation", "async", "defer", "DOM parsing"],
                ["Script execution vs HTML parsing order", "Accessible form labels & errors", "Client vs server validation boundary"],
            ),
        ],
        "advanced": [
            _q(
                "HTML",
                "advanced",
                "Technical Interview",
                "How does the browser construct the DOM and handle Web Components or Shadow DOM encapsulation safely?",
                ["Shadow DOM", "encapsulation", "custom elements", "XSS", "CSP"],
                ["Style and DOM isolation", "Custom element lifecycle", "Sanitization and security considerations"],
            ),
        ],
    },
    "CSS": {
        "beginner": [
            _q(
                "CSS",
                "beginner",
                "Technical Interview",
                "Explain the CSS Box Model and the difference between content-box and border-box sizing.",
                ["margin", "border", "padding", "box-sizing", "border-box"],
                ["All four box model layers", "Layout width calculations", "Why border-box prevents overflow bugs"],
            ),
        ],
        "intermediate": [
            _q(
                "CSS",
                "intermediate",
                "Technical Interview",
                "Compare Flexbox and CSS Grid for responsive SaaS dashboard layouts, including CSS specificity resolution rules.",
                ["one-dimensional", "two-dimensional", "specificity", "cascade", "media queries"],
                ["When to prefer Grid vs Flexbox", "Selector specificity hierarchy", "Responsive breakpoint strategy"],
            ),
        ],
        "advanced": [
            _q(
                "CSS",
                "advanced",
                "Technical Interview",
                "How do stacking contexts, repaint/reflow cycles, and CSS custom properties impact complex dashboard rendering performance?",
                ["reflow", "repaint", "compositor", "transform", "stacking context"],
                ["Layout vs composite-only properties", "Z-index stacking context triggers", "Runtime theming via variables"],
            ),
        ],
    },
    "JavaScript": {
        "beginner": [
            _q(
                "JavaScript",
                "beginner",
                "Technical Interview",
                "Explain the differences between var, let, and const, as well as strict equality (===) versus loose equality (==).",
                ["block scope", "hoisting", "temporal dead zone", "type coercion", "strict equality"],
                ["Scope and reassignment rules", "Coercion pitfalls of ==", "Clean variable declarations"],
            ),
        ],
        "intermediate": [
            _q(
                "JavaScript",
                "intermediate",
                "Technical Interview",
                "Explain the JavaScript Event Loop, Promises, async/await, and the difference between microtasks and macrotasks.",
                ["call stack", "microtask queue", "macrotask", "Promise", "async/await"],
                ["Execution order of synchronous code vs microtasks vs timers", "Error handling with try/catch", "Non-blocking UI behavior"],
            ),
        ],
        "advanced": [
            _q(
                "JavaScript",
                "advanced",
                "Technical Interview",
                "Explain closures, prototypal inheritance, and techniques such as debouncing/throttling to optimize interactive web apps.",
                ["lexical scope", "closure", "prototype chain", "debounce", "throttle"],
                ["Memory retention in closures", "Prototype lookup behavior", "Rate-limiting event handlers cleanly"],
            ),
        ],
    },
    "React": {
        "beginner": [
            _q(
                "React",
                "beginner",
                "Technical Interview",
                "What is the difference between props and state in React, and why should state updates remain immutable?",
                ["props", "state", "re-render", "immutable", "unidirectional data flow"],
                ["Parent-to-child vs component-owned data", "Triggering reconciliation via new references", "Pure rendering predictability"],
            ),
        ],
        "intermediate": [
            _q(
                "React",
                "intermediate",
                "Technical Interview",
                "How do useEffect dependency arrays and cleanup functions work, and what causes stale closures or infinite re-render loops?",
                ["useEffect", "dependencies", "cleanup", "stale closure", "memoization"],
                ["Correct dependency tracking", "Preventing memory leaks on unmount", "Handling async fetches safely"],
            ),
        ],
        "advanced": [
            _q(
                "React",
                "advanced",
                "Technical Interview",
                "How do you diagnose and optimize unnecessary re-renders in large React applications using profiling, memo, and state colocation?",
                ["Profiler", "React.memo", "useCallback", "virtual DOM", "key prop"],
                ["Why stable keys matter in lists", "Measuring before memoizing", "State colocation vs global context splitting"],
            ),
        ],
    },
    "Django": {
        "beginner": [
            _q(
                "Django",
                "beginner",
                "Technical Interview",
                "Describe Django's MVT (Model-View-Template) architecture and how URL routing maps requests to responses.",
                ["model", "view", "template", "ORM", "urls.py"],
                ["Role of each MVT layer", "Request-response lifecycle", "Separation of concerns"],
            ),
        ],
        "intermediate": [
            _q(
                "Django",
                "intermediate",
                "Technical Interview",
                "Explain the N+1 query problem in Django ORM and how select_related and prefetch_related eliminate it.",
                ["N+1 query", "select_related", "prefetch_related", "foreign key", "SQL join"],
                ["Why lazy QuerySets trigger repeated queries", "INNER JOIN vs separate IN lookup", "Query count verification"],
            ),
        ],
        "advanced": [
            _q(
                "Django",
                "advanced",
                "Technical Interview",
                "How do Django middleware, database transactions (atomic), and DRF serializers work together in high-concurrency APIs?",
                ["middleware", "atomic", "transaction", "serializer", "CSRF"],
                ["Request/response middleware ordering", "Transaction rollback integrity", "Validation and serialization performance"],
            ),
        ],
    },
    "Flask": {
        "beginner": [
            _q(
                "Flask",
                "beginner",
                "Technical Interview",
                "Why are Flask Blueprints and the application factory pattern (create_app) used in production backend services?",
                ["Blueprint", "application factory", "modular", "testing", "circular imports"],
                ["Modular route organization", "Creating isolated test/dev app instances", "Configuration injection cleanly"],
            ),
        ],
        "intermediate": [
            _q(
                "Flask",
                "intermediate",
                "Technical Interview",
                "How do Flask application context, request context (`g`, `request`), and JWT authentication decorators enforce route security?",
                ["application context", "request context", "JWT", "decorator", "status code"],
                ["Thread/request isolation via context locals", "Token verification before route handler", "Structured JSON error responses"],
            ),
        ],
        "advanced": [
            _q(
                "Flask",
                "advanced",
                "Technical Interview",
                "How would you deploy a Flask ML inference API reliably with Gunicorn/WSGI workers, connection pooling, and error handling?",
                ["WSGI", "Gunicorn", "workers", "connection pool", "timeout"],
                ["Worker concurrency vs blocking ML calls", "Safe parameterized DB pool reuse", "Graceful validation & error boundaries"],
            ),
        ],
    },
    "Data Structures and Algorithms": {
        "beginner": [
            _q(
                "Data Structures and Algorithms",
                "beginner",
                "Technical Interview",
                "Explain Big-O time and space complexity using linear search, binary search, and hash map lookups as examples.",
                ["Big-O", "O(log n)", "O(n)", "O(1)", "sorted array"],
                ["Correct complexities for all three", "Sorted prerequisite for binary search", "Time-space tradeoff explanation"],
            ),
        ],
        "intermediate": [
            _q(
                "Data Structures and Algorithms",
                "intermediate",
                "Technical Interview",
                "Compare Breadth-First Search (BFS) and Depth-First Search (DFS) on graphs, including data structures used and practical applications.",
                ["queue", "stack", "shortest path", "visited set", "O(V + E)"],
                ["Queue vs recursion/stack mechanics", "Cycle prevention with visited tracking", "Unweighted shortest path vs topological/cycle tasks"],
            ),
        ],
        "advanced": [
            _q(
                "Data Structures and Algorithms",
                "advanced",
                "Technical Interview",
                "How do you recognize when Dynamic Programming applies versus a Greedy strategy, and compare memoization against tabulation?",
                ["optimal substructure", "overlapping subproblems", "memoization", "tabulation", "greedy choice"],
                ["Core DP properties", "Top-down recursion vs bottom-up state table", "Counterexample intuition for greedy failure"],
            ),
        ],
    },
    "Machine Learning": {
        "beginner": [
            _q(
                "Machine Learning",
                "beginner",
                "Technical Interview",
                "Explain the difference between supervised and unsupervised learning, and why splitting data into train and test sets is essential.",
                ["labeled data", "generalization", "overfitting", "train-test split", "regression"],
                ["Clear distinction between labeled vs unlabeled tasks", "Measuring unseen generalization", "Example algorithms for each"],
            ),
        ],
        "intermediate": [
            _q(
                "Machine Learning",
                "intermediate",
                "Technical Interview",
                "Explain the bias-variance tradeoff and how Scikit-learn Pipelines prevent data leakage during cross-validation.",
                ["bias", "variance", "data leakage", "Pipeline", "cross-validation"],
                ["Underfitting vs overfitting behavior", "Fitting scalers/imputers strictly on training folds", "Impact on trustworthy evaluation metrics"],
            ),
        ],
        "advanced": [
            _q(
                "Machine Learning",
                "advanced",
                "Technical Interview",
                "Compare Random Forest (bagging) and Gradient Boosting, and explain how you handle imbalanced classification datasets rigorously.",
                ["bagging", "boosting", "residuals", "precision-recall", "class weights"],
                ["Parallel independent trees vs sequential residual correction", "Why accuracy misleads on skewed classes", "PR-AUC / F1 / threshold tuning strategy"],
            ),
        ],
    },
    "Artificial Intelligence": {
        "beginner": [
            _q(
                "Artificial Intelligence",
                "beginner",
                "Technical Interview",
                "How does Natural Language Processing (NLP) convert raw text into numerical representations for downstream AI applications?",
                ["tokenization", "lemmatization", "TF-IDF", "embeddings", "vocabulary"],
                ["Text normalization steps", "Bag-of-words / TF-IDF vs dense vectors", "Handling out-of-vocabulary terms"],
            ),
        ],
        "intermediate": [
            _q(
                "Artificial Intelligence",
                "intermediate",
                "Technical Interview",
                "Explain how Retrieval-Augmented Generation (RAG) and structured JSON prompt schemas reduce LLM hallucinations in production systems.",
                ["RAG", "grounding", "embeddings", "JSON schema", "validation"],
                ["Retrieving verified context before generation", "Schema validation & deterministic fallbacks", "Citing grounded evidence rather than inventing facts"],
            ),
        ],
        "advanced": [
            _q(
                "Artificial Intelligence",
                "advanced",
                "Technical Interview",
                "Describe how Self-Attention in Transformer architectures scales with sequence length and how you mitigate latency, token cost, and prompt injection.",
                ["self-attention", "quadratic", "context window", "guardrails", "fallback"],
                ["Query-Key-Value attention scaling O(n^2)", "Context budgeting and caching", "Input sanitization & output schema enforcement"],
            ),
        ],
    },
    "Database Management Systems": {
        "beginner": [
            _q(
                "Database Management Systems",
                "beginner",
                "Technical Interview",
                "Explain primary keys, foreign keys, and why relational databases use 1NF, 2NF, and 3NF normalization.",
                ["primary key", "foreign key", "redundancy", "referential integrity", "normalization"],
                ["Key uniqueness and cascade relationships", "Eliminating update/delete anomalies", "Normal form progression"],
            ),
        ],
        "intermediate": [
            _q(
                "Database Management Systems",
                "intermediate",
                "Technical Interview",
                "Explain all four ACID properties in database transactions with a concrete multi-step write failure scenario.",
                ["atomicity", "consistency", "isolation", "durability", "rollback"],
                ["Accurate meaning of each ACID letter", "Commit/rollback behavior on error", "Durability via write-ahead logs"],
            ),
        ],
        "advanced": [
            _q(
                "Database Management Systems",
                "advanced",
                "Technical Interview",
                "Compare MySQL transaction isolation levels (READ COMMITTED vs REPEATABLE READ) and explain how MVCC reduces read-write contention.",
                ["MVCC", "dirty read", "phantom read", "repeatable read", "locks"],
                ["Concurrency anomalies prevented at each level", "Snapshot reads without blocking writers", "Gap locking / deadlock awareness"],
            ),
        ],
    },
    "Operating Systems": {
        "beginner": [
            _q(
                "Operating Systems",
                "beginner",
                "Technical Interview",
                "What is the difference between a process and a thread, and what resources do threads share versus keep private?",
                ["address space", "stack", "registers", "context switch", "isolation"],
                ["Shared heap/code vs separate stack/registers", "Context switch cost comparison", "Fault isolation differences"],
            ),
        ],
        "intermediate": [
            _q(
                "Operating Systems",
                "intermediate",
                "Technical Interview",
                "Explain virtual memory, paging, and page faults, and why thrashing severely degrades system throughput.",
                ["virtual memory", "page table", "TLB", "page fault", "thrashing"],
                ["Virtual-to-physical address translation", "Handling disk swap on page fault", "Working set exceedance causing thrashing"],
            ),
        ],
        "advanced": [
            _q(
                "Operating Systems",
                "advanced",
                "Technical Interview",
                "List the four Coffman conditions required for a deadlock and explain practical deadlock prevention or avoidance strategies.",
                ["mutual exclusion", "hold and wait", "no preemption", "circular wait", "lock ordering"],
                ["All four necessary conditions", "Breaking circular wait via consistent lock hierarchy", "Timeouts and detection tradeoffs"],
            ),
        ],
    },
    "Computer Networks": {
        "beginner": [
            _q(
                "Computer Networks",
                "beginner",
                "Technical Interview",
                "Compare TCP and UDP across reliability, ordering, header overhead, and ideal real-world applications.",
                ["connection-oriented", "three-way handshake", "retransmission", "latency", "packet loss"],
                ["Reliable ordered stream vs connectionless datagrams", "HTTP/DB vs video/DNS tradeoffs", "Handshake & acknowledgment overview"],
            ),
        ],
        "intermediate": [
            _q(
                "Computer Networks",
                "intermediate",
                "Technical Interview",
                "Walk step-by-step through what happens from typing an HTTPS API URL in a browser until the server sends a JSON response.",
                ["DNS", "TCP handshake", "TLS", "HTTP request", "status code"],
                ["DNS resolution", "TCP + TLS certificate negotiation", "HTTP headers/routing and response rendering"],
            ),
        ],
        "advanced": [
            _q(
                "Computer Networks",
                "advanced",
                "Technical Interview",
                "Explain how HTTP/2 multiplexing, TLS 1.3 handshake optimization, and reverse proxies/load balancers improve backend API throughput.",
                ["multiplexing", "head-of-line blocking", "TLS 1.3", "load balancer", "keep-alive"],
                ["Connection reuse & parallel streams", "Reduced RTT in TLS 1.3", "Health checks and horizontal backend routing"],
            ),
        ],
    },
}

HR_BANK: dict[str, dict[str, list[dict[str, Any]]]] = {
    "Self-introduction": {
        "beginner": [
            _q(
                "Self-introduction",
                "beginner",
                "HR Interview",
                "Walk me through your background in 60–90 seconds: your education, core technical focus, and what excites you about this role.",
                ["education", "skills", "project", "interest", "alignment"],
                ["Clear present-past-future structure", "Relevant technical highlights", "Alignment with target career"],
            ),
        ],
        "intermediate": [
            _q(
                "Self-introduction",
                "intermediate",
                "HR Interview",
                "Introduce yourself by connecting one flagship technical project to the engineering value you want to deliver on a product team.",
                ["impact", "problem solved", "tech stack", "collaboration", "goal"],
                ["Concise narrative without reading resume line-by-line", "Measurable project outcome", "Clear motivation"],
            ),
        ],
        "advanced": [
            _q(
                "Self-introduction",
                "advanced",
                "HR Interview",
                "Pitch your engineering identity concisely for a cross-functional hiring panel, emphasizing ownership, trade-off judgment, and growth trajectory.",
                ["ownership", "architecture", "tradeoffs", "mentorship", "business impact"],
                ["Executive clarity and relevance", "Quantified impact across projects", "Role maturity"],
            ),
        ],
    },
    "Strengths and weaknesses": {
        "beginner": [
            _q(
                "Strengths and weaknesses",
                "beginner",
                "HR Interview",
                "What is your strongest technical or analytical strength, and what is one genuine weakness you are actively improving?",
                ["evidence", "example", "self-awareness", "action plan", "progress"],
                ["Strength backed by real proof", "Authentic non-cliche weakness", "Concrete mitigation steps"],
            ),
        ],
        "intermediate": [
            _q(
                "Strengths and weaknesses",
                "intermediate",
                "HR Interview",
                "Describe a piece of constructive feedback you received on your code or communication and how your habits changed afterward.",
                ["feedback", "listening", "adjustment", "verification", "outcome"],
                ["Accountability without defensiveness", "Specific habit/workflow improvement", "Observed positive result"],
            ),
        ],
        "advanced": [
            _q(
                "Strengths and weaknesses",
                "advanced",
                "HR Interview",
                "How do you recognize when one of your core strengths—such as speed or deep technical focus—can become a blind spot under pressure?",
                ["blind spot", "tradeoff", "delegation", "team alignment", "reflection"],
                ["Nuanced self-awareness", "Balancing perfection vs delivery", "Systemic safeguards used"],
            ),
        ],
    },
    "Career goals": {
        "beginner": [
            _q(
                "Career goals",
                "beginner",
                "HR Interview",
                "What are your short-term (1-year) and medium-term (3-year) career goals in technology, and how does this role fit?",
                ["learning", "contribution", "target role", "skill growth", "alignment"],
                ["Realistic progression milestones", "Focus on delivering value first", "Genuine alignment with role"],
            ),
        ],
        "intermediate": [
            _q(
                "Career goals",
                "intermediate",
                "HR Interview",
                "Which specific technical domains or engineering responsibilities do you hope to master over the next two years, and how are you preparing now?",
                ["preparation", "projects", "domain depth", "mentorship", "impact"],
                ["Active current preparation steps", "Clarity on domain specialization", "Consistency with skill roadmap"],
            ),
        ],
        "advanced": [
            _q(
                "Career goals",
                "advanced",
                "HR Interview",
                "How do you evaluate long-term career decisions between deep individual technical specialization versus technical leadership?",
                ["system ownership", "multiplier", "mentoring", "architecture", "impact"],
                ["Thoughtful understanding of both tracks", "Values-driven reasoning", "Long-term adaptability"],
            ),
        ],
    },
    "Teamwork": {
        "beginner": [
            _q(
                "Teamwork",
                "beginner",
                "HR Interview",
                "Describe a team project where members had different skill levels or schedules. How did you help the team deliver smoothly?",
                ["situation", "communication", "division of work", "support", "result"],
                ["Respectful coordination", "Clear ownership split", "Successful delivery outcome"],
            ),
        ],
        "intermediate": [
            _q(
                "Teamwork",
                "intermediate",
                "HR Interview",
                "Tell me about a technical disagreement with a teammate (e.g., architecture, database design, or UI). How did you resolve it?",
                ["objective criteria", "tradeoffs", "active listening", "consensus", "outcome"],
                ["Data/requirement-driven resolution", "Empathy without personal conflict", "Constructive compromise"],
            ),
        ],
        "advanced": [
            _q(
                "Teamwork",
                "advanced",
                "HR Interview",
                "How do you establish shared API contracts, Git workflows, and accountability across teammates when building under tight deadlines?",
                ["contracts", "code review", "integration", "risk management", "communication"],
                ["Proactive cross-team alignment", "Early integration habits", "Measurable reliability gain"],
            ),
        ],
    },
    "Leadership": {
        "beginner": [
            _q(
                "Leadership",
                "beginner",
                "HR Interview",
                "Share an example where you took initiative without being assigned a formal title to unblock a project or help a peer.",
                ["initiative", "action", "unblock", "responsibility", "result"],
                ["Proactive ownership mindset", "Helpful impact on others", "Clear outcome"],
            ),
        ],
        "intermediate": [
            _q(
                "Leadership",
                "intermediate",
                "HR Interview",
                "Describe a time you coordinated milestones for a team project when scope started slipping. How did you reprioritize?",
                ["prioritization", "scope", "MVP", "stakeholders", "delivery"],
                ["Cutting non-critical scope cleanly", "Transparent team alignment", "On-time delivery"],
            ),
        ],
        "advanced": [
            _q(
                "Leadership",
                "advanced",
                "HR Interview",
                "Tell me about a difficult technical or team decision you championed that initially faced skepticism, and how you earned trust.",
                ["alignment", "evidence", "prototype", "accountability", "impact"],
                ["Persuasion through evidence/prototypes", "Shared credit and ownership", "Long-term outcome"],
            ),
        ],
    },
    "Problem-solving": {
        "beginner": [
            _q(
                "Problem-solving",
                "beginner",
                "HR Interview",
                "Tell me about a tough bug or unexpected failure you faced in an academic or hackathon project. What debugging process did you follow?",
                ["reproduce", "root cause", "logs", "hypothesis", "verification"],
                ["Systematic diagnosis rather than guessing", "Isolation of root cause", "Verification test added"],
            ),
        ],
        "intermediate": [
            _q(
                "Problem-solving",
                "intermediate",
                "HR Interview",
                "Describe a situation where requirements were ambiguous or incomplete. How did you gather clarity and validate your solution?",
                ["clarifying questions", "assumptions", "iteration", "feedback", "result"],
                ["Proactive requirement discovery", "Validating assumptions early", "Concrete outcome"],
            ),
        ],
        "advanced": [
            _q(
                "Problem-solving",
                "advanced",
                "HR Interview",
                "Walk me through a high-stakes failure under a strict deadline where you had to choose between a quick patch and a structural fix.",
                ["root cause", "mitigation", "risk", "follow-up", "prevention"],
                ["Pragmatic incident triage", "Preventing recurrence afterward", "Measured recovery"],
            ),
        ],
    },
    "Project explanation": {
        "beginner": [
            _q(
                "Project explanation",
                "beginner",
                "HR Interview",
                "Explain your favorite project to a non-technical stakeholder: what problem does it solve, how does it work, and what was your personal contribution?",
                ["problem statement", "user value", "architecture", "contribution", "outcome"],
                ["Jargon-free business clarity", "Clear personal vs team ownership", "Tangible value"],
            ),
        ],
        "intermediate": [
            _q(
                "Project explanation",
                "intermediate",
                "HR Interview",
                "Walk me through the architecture of your most challenging project, key database or model design choices, and one bottleneck you solved.",
                ["architecture", "data flow", "tradeoff", "bottleneck", "metrics"],
                ["End-to-end technical clarity", "Justified technology decisions", "Quantified improvement"],
            ),
        ],
        "advanced": [
            _q(
                "Project explanation",
                "advanced",
                "HR Interview",
                "If you were to rebuild your flagship project for 10x scale and strict production security tomorrow, what three architectural changes would you make first?",
                ["scalability", "security", "observability", "caching", "tradeoffs"],
                ["Honest critique of current limits", "Prioritized scaling & security upgrades", "Cost/complexity awareness"],
            ),
        ],
    },
    "Behavioral questions": {
        "beginner": [
            _q(
                "Behavioral questions",
                "beginner",
                "HR Interview",
                "Using the STAR method (Situation, Task, Action, Result), describe a goal you missed or nearly missed and what you learned.",
                ["situation", "task", "action", "result", "lesson learned"],
                ["Complete STAR structure", "Honest accountability", "Applied learning afterward"],
            ),
        ],
        "intermediate": [
            _q(
                "Behavioral questions",
                "intermediate",
                "HR Interview",
                "Tell me about a time you had to learn an unfamiliar framework or domain rapidly to meet a project milestone.",
                ["strategy", "documentation", "prototype", "application", "result"],
                ["Structured rapid-learning approach", "Translating study into working output", "Delivered result"],
            ),
        ],
        "advanced": [
            _q(
                "Behavioral questions",
                "advanced",
                "HR Interview",
                "Describe a high-pressure conflict between code quality/security and shipping speed. How did you communicate the risk and decide?",
                ["risk assessment", "communication", "quality", "compromise", "outcome"],
                ["Clear framing of engineering risk", "Constructive stakeholder alignment", "Sustainable resolution"],
            ),
        ],
    },
}


def get_rule_based_technical_questions(
    count: int,
    difficulty: str,
    focus_topic: str | None = None,
    priority_topics: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Select curated technical questions across requested topic(s) and difficulty."""
    pool: list[dict[str, Any]] = []
    seen_prompts: set[str] = set()

    def _add_topic(topic_name: str, target_diff: str) -> None:
        by_diff = TECHNICAL_BANK.get(topic_name, {})
        for q in by_diff.get(target_diff, []):
            if q["question_text"] not in seen_prompts:
                seen_prompts.add(q["question_text"])
                pool.append(dict(q))

    if focus_topic and focus_topic in TECHNICAL_BANK:
        _add_topic(focus_topic, difficulty)
        for other_diff in DIFFICULTY_LEVELS:
            if other_diff != difficulty:
                _add_topic(focus_topic, other_diff)

    ordered_topics: list[str] = []
    for pt in (priority_topics or []):
        mapped = SKILL_TO_TECH_TOPIC.get(pt.lower(), pt)
        if mapped in TECHNICAL_BANK and mapped not in ordered_topics:
            ordered_topics.append(mapped)
    for t in TECHNICAL_TOPICS:
        if t not in ordered_topics:
            ordered_topics.append(t)

    # First pass at requested difficulty across prioritized topics
    for topic in ordered_topics:
        _add_topic(topic, difficulty)

    # Second pass across adjacent difficulties if count > pool size
    for other_diff in DIFFICULTY_LEVELS:
        if other_diff == difficulty:
            continue
        for topic in ordered_topics:
            _add_topic(topic, other_diff)

    return pool[:count]


def get_rule_based_hr_questions(
    count: int,
    difficulty: str,
    focus_topic: str | None = None,
) -> list[dict[str, Any]]:
    """Select curated HR / behavioral questions across requested topic(s) and difficulty."""
    pool: list[dict[str, Any]] = []
    seen: set[str] = set()

    def _add(topic_name: str, target_diff: str) -> None:
        for q in HR_BANK.get(topic_name, {}).get(target_diff, []):
            if q["question_text"] not in seen:
                seen.add(q["question_text"])
                pool.append(dict(q))

    if focus_topic and focus_topic in HR_BANK:
        _add(focus_topic, difficulty)
        for d in DIFFICULTY_LEVELS:
            if d != difficulty:
                _add(focus_topic, d)

    for topic in HR_TOPICS:
        _add(topic, difficulty)
    for d in DIFFICULTY_LEVELS:
        if d != difficulty:
            for topic in HR_TOPICS:
                _add(topic, d)

    return pool[:count]

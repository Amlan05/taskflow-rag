"""Candidate profile distilled from both resumes (Java-focused and Python-focused).

Edit this file to tune what counts as a relevant job.
"""

from jobhunt.core import config

NAME = config.CANDIDATE_NAME
EMAIL = config.CANDIDATE_EMAIL
PHONE = config.CANDIDATE_PHONE
LINKEDIN = config.CANDIDATE_LINKEDIN
COLLEGE = "NIT Rourkela"

# Markers that identify an NIT Rourkela alum in a LinkedIn headline/snippet.
ALMA_MATER_PATTERNS = [
    r"\bnit\s*[-,]?\s*rourkela\b",
    r"national institute of technology,?\s*rourkela",
    r"\bnitr\b",
    r"\bnit\s*rkl\b",
    r"\brourkela\b",
]

# skill -> (weight, regex patterns). Weight reflects how central it is to the resumes.
SKILLS = {
    # core: the strongest selling points
    "Java": (5, [r"\bjava\b(?!\s*script)", r"\bjava\s*(8|11|17|21)\b", r"\bj2ee\b"]),
    "Spring Boot": (5, [r"spring\s*[\s-]?boot", r"\bspring\b(?!\s*(?:20\d\d|semester|break))"]),
    "Kafka": (4, [r"\bkafka\b"]),
    "Redis": (3, [r"\bredis\b"]),
    "PostgreSQL": (3, [r"\bpostgres(ql)?\b"]),
    "Python": (4, [r"\bpython\b"]),
    "Microservices": (4, [r"micro[\s-]?services?"]),
    "REST APIs": (3, [r"\brest(ful)?\s*(apis?|services|web\s*services|endpoints)\b", r"\brestful\b"]),
    "Multithreading": (3, [r"multi[\s-]?thread", r"\bconcurren(cy|t)\b", r"thread[\s-]?safe"]),
    "Distributed Systems": (3, [r"distributed\s*systems?", r"\bscalab(le|ility)\b"]),
    "Event-Driven": (3, [r"event[\s-]?driven", r"\bmessage\s*(queue|broker)s?\b", r"\bpub/?sub\b"]),
    "Low Latency": (4, [r"low[\s-]?latency", r"high[\s-]?performance", r"real[\s-]?time"]),
    "DSA / Problem Solving": (2, [r"data\s*structures?", r"\balgorithms?\b", r"problem[- ]solving"]),
    "System Design": (2, [r"system\s*design", r"\blld\b", r"\bhld\b"]),
    # secondary: good supporting matches
    "SQL": (2, [r"\bsql\b", r"\bmysql\b", r"\brdbms\b"]),
    "Netty": (3, [r"\bnetty\b"]),
    "Protobuf / gRPC": (3, [r"\bprotobuf\b", r"protocol\s*buffers", r"\bgrpc\b"]),
    "TCP / Networking": (2, [r"\btcp(/ip)?\b", r"\bsockets?\b", r"websockets?"]),
    "C# / .NET": (2, [r"\bc#", r"\.net\b", r"\bdotnet\b"]),
    "C++": (1, [r"\bc\+\+"]),
    "FastAPI": (2, [r"\bfastapi\b"]),
    "Celery": (2, [r"\bcelery\b"]),
    "asyncio": (2, [r"\basyncio\b", r"\basync(hronous)?\s*(programming|i/o|io)\b"]),
    "Docker": (2, [r"\bdocker\b", r"\bcontaineri[sz]"]),
    "Kubernetes": (2, [r"\bkubernetes\b", r"\bk8s\b"]),
    "AWS": (1, [r"\baws\b", r"amazon web services"]),
    "MongoDB": (1, [r"\bmongo(db)?\b"]),
    "JUnit / Mockito": (2, [r"\bjunit\b", r"\bmockito\b"]),
    "Pytest": (1, [r"\bpytest\b"]),
    "Prometheus / Grafana": (1, [r"\bprometheus\b", r"\bgrafana\b"]),
    "Linux": (1, [r"\blinux\b", r"\bunix\b"]),
    "CI/CD": (1, [r"\bci\s*/\s*cd\b", r"\bjenkins\b", r"github\s*actions"]),
    "React": (1, [r"\breact(\.js|js)?\b"]),
    "Node.js": (1, [r"\bnode(\.js|js)?\b", r"\bexpress(\.js)?\b"]),
    "Angular": (1, [r"\bangular\b"]),
    "Pandas / NumPy": (1, [r"\bpandas\b", r"\bnumpy\b"]),
    "JWT / Auth": (1, [r"\bjwt\b", r"\boauth\b"]),
    "Hibernate / JPA": (2, [r"\bhibernate\b", r"\bjpa\b"]),
}

# Trading / fintech domain experience earns a bonus.
DOMAIN_PATTERNS = [
    r"\btrading\b", r"\bfintech\b", r"capital\s*markets?", r"\bhft\b", r"\bquant",
    r"market\s*data", r"order\s*(management|execution|routing)", r"\boms\b", r"\bexchanges?\b",
    r"\brisk\b", r"\bp&l\b", r"\bpnl\b", r"\bderivatives\b", r"\boptions\b", r"\bbroker",
    r"\bpayments?\b", r"\bbanking\b", r"investment\s*bank",
]

# Tech that often appears in JDs but is not on the resumes (reported as gaps).
GAP_TECH = {
    "Go": r"\bgolang\b|\bgo\s*lang",
    "Rust": r"\brust\b",
    "Scala": r"\bscala\b",
    "Kotlin": r"\bkotlin\b",
    "TypeScript": r"\btypescript\b",
    "GraphQL": r"\bgraphql\b",
    "RabbitMQ": r"\brabbitmq\b",
    "Elasticsearch": r"\belastic\s*search\b|\belk\b",
    "Cassandra": r"\bcassandra\b",
    "DynamoDB": r"\bdynamo\s*db\b",
    "Spark": r"\bspark\b",
    "Hadoop": r"\bhadoop\b",
    "Airflow": r"\bairflow\b",
    "Terraform": r"\bterraform\b",
    "GCP": r"\bgcp\b|google\s*cloud",
    "Azure": r"\bazure\b",
    "Oracle": r"\boracle\b",
    "Spring Cloud": r"spring\s*cloud",
    "Django": r"\bdjango\b",
    "Flask": r"\bflask\b",
    "Snowflake": r"\bsnowflake\b",
}

# Title signals --------------------------------------------------------------
# Strong reject: seniority/role mismatch for ~1.4 years of experience.
TITLE_REJECT = [
    r"\bsenior\b", r"\bsr\.?\b", r"\blead\b", r"\bprincipal\b", r"\bstaff\b", r"\barchitect\b",
    r"\bmanager\b", r"\bdirector\b", r"\bhead\b", r"\bvp\b", r"vice\s*president",
    r"\b(iii|iv|v)\b", r"\b(sde|engineer|developer)\s*[\s-]?\s*(3|4|5)\b", r"\bl[4-9]\b",
    r"\bintern(ship)?\b", r"\btrainee\b", r"\bapprentice\b",
    r"\bqa\b", r"\btest(ing|er)?\b", r"\bsdet\b", r"tester\b", r"\bquality\b",
    r"\bsales\b", r"\bmarketing\b", r"\bsupport\b", r"\bhelp\s*desk\b", r"\bconsultant\b",
    r"\bsalesforce\b", r"\bsap\b", r"\bservicenow\b", r"\bmainframe\b", r"\bcobol\b", r"\bphp\b",
    r"\bandroid\b", r"\bios\b", r"\bflutter\b", r"\bunity\b", r"\bembedded\b", r"\bfirmware\b",
    r"\bdata\s*(analyst|scientist|entry)\b", r"\bbusiness\s*analyst\b", r"\bpega\b",
    r"\bui\s*/?\s*ux\b", r"\bdesigner\b", r"\bnetwork\s*engineer\b", r"\bhardware\b",
    r"\bmechanical\b", r"\bcivil\b", r"\belectrical\b", r"\bteacher\b", r"\btutor\b", r"\bfaculty\b",
]

# title regex -> points (best match wins, max 35)
TITLE_POSITIVE = [
    (r"back[\s-]?\s*end", 35),
    (r"\bjava\b(?!\s*script)", 33),
    (r"spring\s*boot", 33),
    (r"low[\s-]?latency|trading\s*(systems?|platform|technology)|quant(itative)?\s*developer", 35),
    (r"\bkafka\b|\bmicroservices?\b|distributed\s*systems?", 32),
    (r"\bpython\b", 30),
    (r"\b(sde|swe)\b|software\s*development\s*engineer", 30),
    (r"software\s*(engineer|developer)", 28),
    (r"platform\s*engineer|api\s*(developer|engineer)", 27),
    (r"full\s*[\s-]?\s*stack", 20),
    (r"\bc#|\.net\b", 18),
    (r"application\s*(developer|engineer)|programmer", 18),
    (r"\bdeveloper\b|\bengineer\b", 12),
]

# LinkedIn search queries (location is India). Order matters: best tracks first.
LINKEDIN_QUERIES = [
    "Java Backend Developer",
    "Java Developer",
    "Spring Boot Developer",
    "Backend Engineer",
    "Backend Developer",
    "Software Engineer Java",
    "Python Backend Developer",
    "Python Developer",
    "Software Development Engineer",
    "SDE 1",
    "Software Engineer",
    "Software Developer",
    "Associate Software Engineer",
    "Software Engineer II",
    "Kafka Developer",
    "Low Latency Developer",
    "Trading Systems Developer",
    "Quant Developer",
    "Full Stack Developer Java",
]

ADZUNA_QUERIES = [
    "java developer",
    "backend developer",
    "spring boot",
    "python developer",
    "software engineer",
    "backend engineer",
]

# Hiring posts: people posting "we're hiring, send your resume to x@y.com".
# Hiring posts. "Send your resume to x@y.com" searches mostly return staffing agencies, so these target
# people who hire for their own team: engineering managers, founders, and employees of top companies.
FIRECRAWL_POST_QUERIES = [
    'site:linkedin.com/posts "my team" hiring "backend engineer" India',
    """site:linkedin.com/posts "I'm hiring" "software engineer" Bangalore""",
    'site:linkedin.com/posts "we are hiring" SDE Bengaluru "referral"',
    'site:linkedin.com/posts hiring "java" "spring boot" "1-3 years" India',
]

# Employees of these companies who post about hiring (LinkedIn company names, max 20 per group).
_POST_COMPANIES_PRODUCT = [
    "Flipkart", "PhonePe", "Razorpay", "CRED", "Zerodha", "Groww", "Swiggy", "Zomato", "Meesho", "Zepto",
    "Paytm", "Dream11", "Upstox", "Juspay", "Rippling", "Postman", "BrowserStack", "Freshworks", "Myntra", "Navi",
]
_POST_COMPANIES_FINANCE = [
    "Goldman Sachs", "JPMorganChase", "Morgan Stanley", "Deutsche Bank", "Barclays", "Citi", "Mastercard", "Visa",
    "American Express", "PayPal", "Tower Research Capital", "Graviton Research Capital", "Quadeye", "AlphaGrep",
    "Optiver", "Squarepoint Capital", "NK Securities Research", "Arcesium", "D. E. Shaw & Co.", "Clearwater Analytics",
]
_POST_COMPANIES_TECH = [
    "Google", "Microsoft", "Amazon", "Atlassian", "Uber", "Salesforce", "Adobe", "Oracle", "Intuit",
    "Walmart Global Tech India", "Rubrik", "Nutanix", "Databricks", "Confluent", "MongoDB", "Zscaler", "Okta",
    "Stripe", "Coinbase", "Cisco",
]

# Each entry is one Apify run: (label, actor filters, posts per query). ~150 posts/day at $0.002 each.
# The company filter silently returns nothing with more than ~10 companies, so they go in groups of 10.
_COMPANY_GROUPS = [
    ("Indian product cos", _POST_COMPANIES_PRODUCT[:10]), ("Indian product cos 2", _POST_COMPANIES_PRODUCT[10:]),
    ("Banks & fintech", _POST_COMPANIES_FINANCE[:10]), ("Trading & fintech", _POST_COMPANIES_FINANCE[10:]),
    ("Big tech", _POST_COMPANIES_TECH[:10]), ("SaaS & infra", _POST_COMPANIES_TECH[10:]),
]
APIFY_POST_SEARCHES = [
    # "hiring engineer": ~9 in 10 results are engineering roles (plain "hiring" was 1 in 10 - ops, sales, payroll).
    *[(label, {"searchQueries": ["hiring engineer"], "authorsCompanies": group}, 15) for label, group in _COMPANY_GROUPS],
    ("Engineering managers", {"searchQueries": ["hiring Bengaluru", "hiring Bangalore", "hiring India"],
                              "authorKeywords": "Engineering Manager"}, 10),
    ("Startup founders", {"searchQueries": ["hiring backend developer India"], "authorKeywords": "Founder"}, 15),
    ("Email-your-resume posts", {"searchQueries": ["hiring java developer send resume"]}, 15),
]

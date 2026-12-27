"""Top companies for this profile, by tier. Edit freely - names are matched case-insensitively,
ignoring 'Pvt Ltd', 'India', punctuation etc. Add aliases for alternate spellings."""
from jobhunt.core.models import clean_company, normalize

TIERS = {
    "Big Tech": [
        "Google", "Microsoft", "Amazon", "Amazon Web Services", "AWS", "Meta", "Apple", "Atlassian", "Uber",
        "LinkedIn", "Salesforce", "Adobe", "Oracle", "Intuit", "ServiceNow", "Walmart Global Tech", "Walmart",
        "Amazon Web Services (AWS)", "Amazon Development Centre", "Rubrik", "Nutanix", "Netflix", "Nvidia", "Qualcomm", "Intel",
    ],
    "Trading / HFT": [
        "Tower Research Capital", "Tower Research", "Graviton Research Capital", "Graviton", "Quadeye",
        "AlphaGrep", "AlphaGrep Securities", "Optiver", "Squarepoint Capital", "Squarepoint", "Jane Street",
        "Da Vinci", "Da Vinci Trading", "iRage", "iRage Capital", "NK Securities", "NK Securities Research",
        "QuantBox", "QuantBox Research", "Dolat Capital", "WorldQuant", "Millennium", "Millennium Management",
        "Citadel", "Citadel Securities", "Hudson River Trading", "IMC Trading", "Jump Trading", "Nuvama",
        "Edelweiss", "Estee Advisors", "Futures First", "Trexquant", "Two Sigma",
    ],
    "Banks & Fintech MNC": [
        "Goldman Sachs", "JPMorgan Chase", "JPMorganChase", "JP Morgan", "J.P. Morgan", "JPMorgan",
        "Morgan Stanley", "Deutsche Bank", "Barclays", "Citi", "Citigroup", "Citibank", "Citicorp", "UBS",
        "BNY", "BNY Mellon", "Nomura", "Wells Fargo", "Mastercard", "Visa", "American Express", "PayPal",
        "Clearwater Analytics", "BlackRock", "Arcesium", "D. E. Shaw", "DE Shaw", "D.E. Shaw", "HSBC",
        "Standard Chartered", "State Street", "Northern Trust", "Fidelity", "Fidelity Investments",
        "Bank of America", "Societe Generale", "BNP Paribas", "Credit Suisse", "Morningstar", "MSCI",
    ],
    "Indian Product": [
        "Flipkart", "PhonePe", "Razorpay", "CRED", "Zerodha", "Groww", "Swiggy", "Zomato", "Eternal", "Meesho",
        "Zepto", "Paytm", "Dream11", "Dream Sports", "Upstox", "Navi", "Slice", "Juspay", "Rippling", "Postman",
        "BrowserStack", "Freshworks", "Zoho", "Sprinklr", "InMobi", "Myntra", "Ola", "Ather Energy", "Nykaa",
        "ShareChat", "Urban Company", "Pine Labs", "Jupiter", "Fi Money", "Smallcase", "Angel One", "Dhan", "CoinDCX",
    ],
    "SaaS & Infra": [
        "Confluent", "Databricks", "Snowflake", "MongoDB", "Elastic", "Cisco", "VMware", "Broadcom", "Gojek",
        "Grab", "Booking.com", "Booking Holdings", "Expedia", "Expedia Group", "Thoughtworks", "Twilio",
        "Stripe", "Coinbase", "Cloudflare", "Datadog", "Okta", "Palo Alto Networks", "Zscaler", "Akamai",
        "Red Hat", "SAP Labs", "Visa Inc", "Wise", "Agoda", "Airbnb", "DoorDash", "Rakuten",
    ],
}

TIER_ORDER = list(TIERS)

# Words that may follow a company name without changing which company it is
# ("Goldman Sachs Services", "Citicorp Technologies"). Anything else ("Elastic Run") is not a match.
_GENERIC = {
    "services", "service", "technologies", "technology", "tech", "solutions", "software", "labs", "lab",
    "global", "group", "co", "company", "and", "capital", "securities", "research", "financial", "finance",
    "holdings", "international", "corp", "systems", "digital", "center", "centre", "development", "india",
    "advantage", "r", "d", "rd", "idc", "engineering", "innovation", "bangalore", "bengaluru", "hyderabad", "pune", "mumbai", "gurgaon", "gurugram", "chennai", "noida",
}

# normalized alias -> tier
_ALIASES = {}
for _tier, _names in TIERS.items():
    for _n in _names:
        _ALIASES.setdefault(normalize(clean_company(_n)), _tier)


def tier_for(company):
    """'JPMorgan Chase & Co.' -> 'Banks & Fintech MNC'; unknown -> ''."""
    c = normalize(clean_company(company))
    if not c:
        return ""
    if c in _ALIASES:
        return _ALIASES[c]
    compact = c.replace(" ", "")
    for alias, tier in _ALIASES.items():
        # 'goldman sachs services' starts with 'goldman sachs'; 'jpmorganchase' == 'jp morgan chase' compacted
        if compact == alias.replace(" ", ""):
            return tier
        if c.startswith(alias + " ") and all(w in _GENERIC for w in c[len(alias):].split()):
            return tier
    return ""

LOGIN_URL = "https://www.hackerrank.com/auth/login"
DASHBOARD_URL = "https://www.hackerrank.com/dashboard"

AVATAR_SELECTORS = [
    "[data-analytics='NavBarProfile']",
    "img[alt*='avatar']",
    "img[alt*='Avatar']",
    "a[href*='/profile/'] img",
    "[class*='nav-avatar']",
    "[class*='NavProfile']",
    "[class*='profile-icon']",
    "[class*='avatar']",
    "nav img[src*='gravatar']",
    "nav img[src*='profile']",
]

STATEMENT_SELECTORS = [
    "#problem-statement",
    "div[data-attr1='problem-statement']",
    ".challenge-body-html",
    ".challenge-content",
]

EDITOR_SELECTORS = [
    ".monaco-editor",
]

LANG_SELECTORS = [
    # native <select>
    "select[name='language']",
    "select[data-attr2='language']",
    "select",
    # React-Select / custom dropdown trigger showing current language
    "[class*='language-dropdown']",
    "[data-attr2='language']",
    ".Select-control",
    # current language text (click to open dropdown)
    "div:has-text('C++11')",
    "div:has-text('C++')",
    "div:has-text('Java')",
    "div:has-text('Python')",
]

SUBMIT_SELECTORS = [
    "button:has-text('Submit Code')",
    "button:has-text('Submit')",
]

VERDICT_SELECTORS = [
    "[data-attr2='submission-status']",
    ".status",
    ".testcase-status",
]

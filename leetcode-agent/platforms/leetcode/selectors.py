LANG_SELECTORS = [
    "[data-cy='lang-select']",
    "button:has-text('Python3')",
    "button:has-text('Python')",
    "button:has-text('C++')",
    "button:has-text('Java')",
]

SUBMIT_SELECTORS = [
    "[data-cy='submit-code-btn']",
    "button:has-text('Submit')",
]

CONFIRM_SELECTORS = [
    "[role='dialog'] button:has-text('Submit')",
    "[role='dialog'] button:has-text('Confirm')",
]

AVATAR_SELECTORS = [
    "[data-cy='nav-user-avatar']",
    "[data-testid='user-avatar']",
    "img[alt*='Avatar']",
    "img[alt*='avatar']",
    "a[href*='/profile/'] img",
]

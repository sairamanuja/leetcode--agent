VERDICTS = (
    "All test cases passed",
    "Accepted",
    "Wrong Answer",
    "Runtime Error",
    "Time Limit Exceeded",
    "Compilation Error",
    "Terminated due to timeout",
    "Segmentation Fault",
)

# Maps HackerRank page text → canonical verdict used by the rest of the agent
VERDICT_MAP: dict[str, str] = {
    "All test cases passed": "Accepted",
    "Terminated due to timeout": "Time Limit Exceeded",
    "Segmentation Fault": "Runtime Error",
}

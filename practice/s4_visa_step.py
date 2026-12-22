"""Practice 4 (after section 4): stream one more step.   Check:  uv run practice/check.py 4
Give the report agent a sixth step, 'Checking visas'. A streaming caller must see 12 events instead of 11."""
from a2alab.agents import ReportAgent


class VisaReport(ReportAgent):
    pass            # your code here (look at ReportAgent.STEPS in a2alab/agents.py)

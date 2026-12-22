from a2alab.agents import ReportAgent


class VisaReport(ReportAgent):
    STEPS = ReportAgent.STEPS + ["Checking visas"]

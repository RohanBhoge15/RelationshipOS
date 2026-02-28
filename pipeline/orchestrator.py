"""Pipeline Orchestrator — Chains all 7 stages with state management and logging."""
import time
import json
from datetime import datetime


class PipelineState:
    """State object that flows through the pipeline."""

    def __init__(self):
        self.started_at = datetime.now().isoformat()
        self.stages_completed = []
        self.stage_results = {}
        self.stage_timings = {}
        self.errors = []
        self.status = "initialized"

    def log_stage(self, name: str, result: dict, duration: float):
        self.stages_completed.append(name)
        self.stage_results[name] = result
        self.stage_timings[name] = round(duration, 2)

    def to_dict(self) -> dict:
        return {
            "started_at": self.started_at,
            "status": self.status,
            "stages_completed": self.stages_completed,
            "stage_timings": self.stage_timings,
            "errors": self.errors,
            "total_time": sum(self.stage_timings.values()),
        }


class RelationshipPipeline:
    """Orchestrates the 7-stage RelationshipOS pipeline."""

    def __init__(self, progress_callback=None):
        self.state = PipelineState()
        self.progress_callback = progress_callback or (lambda *a: None)

    def _run_stage(self, name: str, fn, *args, **kwargs):
        """Run a single stage with timing and error handling."""
        self.progress_callback(name, "running")
        start = time.time()
        try:
            result = fn(*args, **kwargs)
            duration = time.time() - start
            self.state.log_stage(name, {"success": True, "summary": str(result)[:200]}, duration)
            self.progress_callback(name, "done", duration)
            return result
        except Exception as e:
            duration = time.time() - start
            self.state.log_stage(name, {"success": False, "error": str(e)}, duration)
            self.state.errors.append(f"{name}: {e}")
            self.progress_callback(name, "error", duration, str(e))
            return None

    def run(self, chat_file: str, energy_budget: int = 7) -> PipelineState:
        """Execute the full pipeline."""
        self.state.status = "running"

        # Stage 1: Ingest
        from pipeline.stage1_ingest import ingest
        ingest_result = self._run_stage("Stage 1: Data Ingestion", ingest, chat_file)
        if not ingest_result or ingest_result.get("status") != "success":
            self.state.status = "failed"
            return self.state

        # Stage 2: Feature Extraction
        from pipeline.stage2_features import extract_features
        features = self._run_stage("Stage 2: Feature Extraction", extract_features)

        # Stage 3: Behavioral Analysis (LLM)
        from pipeline.stage3_behavioral import analyze_all_contacts
        behavioral = self._run_stage("Stage 3: Behavioral Analysis", analyze_all_contacts)

        # Stage 4: Scoring
        from pipeline.stage4_scoring import score_all_contacts
        scores = self._run_stage("Stage 4: Relationship Scoring", score_all_contacts)

        # Stage 5: Decisions
        from pipeline.stage5_decisions import generate_decisions
        decisions = self._run_stage("Stage 5: Decision Engine", generate_decisions, energy_budget)

        # Stage 6: Action Execution
        from pipeline.stage6_actions import execute_actions
        actions = self._run_stage("Stage 6: Action Execution", execute_actions)

        # Build pipeline traces for explainability
        from utils.trace import build_traces_after_pipeline
        self._run_stage("Trace Builder", build_traces_after_pipeline)

        # Stage 7 is triggered by user interaction (feedback loop)
        self.state.log_stage("Stage 7: Feedback Loop", {"success": True, "summary": "Ready for user feedback"}, 0)
        self.progress_callback("Stage 7: Feedback Loop", "ready")

        self.state.status = "completed"
        return self.state

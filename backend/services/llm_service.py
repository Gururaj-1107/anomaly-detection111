"""
LLM Explainability Service
Uses Gemini (Google) + Groq (Llama) for:
- Root cause analysis of detected anomalies
- Investigation path suggestions
- Natural language alert summaries
- Historical pattern matching descriptions
"""

import os
import json
import logging
from typing import Dict, List, Optional, Any
import asyncio

logger = logging.getLogger(__name__)


class GeminiService:
    """Google Gemini API integration for deep analysis."""

    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY", "")
        self.model = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
        self.available = bool(self.api_key and self.api_key != "your_gemini_api_key_here")

    async def analyze(self, prompt: str) -> str:
        if not self.available:
            return "Gemini API key not configured. Add GEMINI_API_KEY to .env file."
        try:
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)
            model = genai.GenerativeModel(self.model)
            response = model.generate_content(prompt)
            return response.text
        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            return f"Gemini analysis unavailable: {str(e)}"


class GroqService:
    """Groq API integration for fast inference (root cause alerts)."""

    def __init__(self):
        self.api_key = os.getenv("GROQ_API_KEY", "")
        self.model = os.getenv("GROQ_MODEL", "llama3-70b-8192")
        self.available = bool(self.api_key and self.api_key != "your_groq_api_key_here")

    async def analyze(self, prompt: str) -> str:
        if not self.available:
            return "Groq API key not configured. Add GROQ_API_KEY to .env file."
        try:
            from groq import Groq
            client = Groq(api_key=self.api_key)
            chat_completion = client.chat.completions.create(
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are an expert industrial IoT engineer and data scientist "
                            "specializing in anomaly detection for turbofan engines and industrial systems. "
                            "Provide concise, actionable insights. Use technical terminology appropriately. "
                            "Keep responses under 300 words unless asked for more detail."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                model=self.model,
                max_tokens=500,
                temperature=0.3,
            )
            return chat_completion.choices[0].message.content
        except Exception as e:
            logger.error(f"Groq API error: {e}")
            return f"Groq analysis unavailable: {str(e)}"


class LLMExplainabilityService:
    """
    Orchestrates Gemini + Groq for different explainability tasks.
    - Groq: Fast real-time alerts (low latency)
    - Gemini: Deep analysis and investigation paths (higher quality)
    """

    def __init__(self):
        self.gemini = GeminiService()
        self.groq = GroqService()

    def _format_anomaly_context(
        self,
        anomaly_result: Dict,
        sensor_readings: Dict[str, float],
        contributing_signals: List[Dict],
        historical_similar: List[Dict],
        dataset_info: str = "NASA CMAPSS Turbofan Engine Degradation",
    ) -> str:
        """Build a rich context string for LLM prompts."""
        top_signals = ", ".join(
            [f"{s['signal']} (importance={s['importance']:.2%})" for s in contributing_signals[:5]]
        )
        history_str = ""
        if historical_similar:
            history_str = "\n".join(
                [
                    f"  - Cycle {h.get('time_cycle', '?')}, Unit {h.get('unit_id', '?')}: score={h.get('anomaly_score', 0):.3f}, severity={h.get('severity', '?')}, RUL={h.get('rul', '?')}"
                    for h in historical_similar[:3]
                ]
            )
        else:
            history_str = "  No similar historical anomalies found."

        context = f"""
=== ANOMALY DETECTION ALERT ===
Dataset: {dataset_info}
Timestamp: {anomaly_result.get('timestamp', 'N/A')}
Overall Anomaly Score: {anomaly_result.get('anomaly_score', 0):.4f} / 1.0
Severity Level: {anomaly_result.get('severity', 'unknown').upper()}

=== MODEL CONSENSUS ===
{chr(10).join([f"  - {k}: {v:.4f}" for k, v in anomaly_result.get('model_scores', {}).items()])}

=== TOP CONTRIBUTING SIGNALS ===
{top_signals}

=== CURRENT SENSOR READINGS (sample) ===
{chr(10).join([f"  {k}: {v:.4f}" for k, v in list(sensor_readings.items())[:10]])}

=== SIMILAR HISTORICAL EVENTS ===
{history_str}
"""
        return context

    async def get_quick_alert(
        self,
        anomaly_result: Dict,
        sensor_readings: Dict[str, float],
        contributing_signals: List[Dict],
    ) -> str:
        """Fast alert via Groq (low latency, ~1 second)."""
        context = self._format_anomaly_context(
            anomaly_result, sensor_readings, contributing_signals, []
        )
        prompt = f"""
{context}

Based on this anomaly detection alert, provide a CONCISE (3-4 sentences) operator alert that:
1. States what is happening in plain language
2. Names the 2-3 most critical signals to watch
3. Recommends the single most important immediate action

Format: Direct, urgent, no bullet points. Like a message to an on-call engineer.
"""
        return await self.groq.analyze(prompt)

    async def get_root_cause_analysis(
        self,
        anomaly_result: Dict,
        sensor_readings: Dict[str, float],
        contributing_signals: List[Dict],
        historical_similar: List[Dict],
    ) -> str:
        """Deep root cause analysis via Gemini (higher quality, ~3 seconds)."""
        context = self._format_anomaly_context(
            anomaly_result, sensor_readings, contributing_signals, historical_similar
        )
        prompt = f"""
{context}

As an expert industrial IoT engineer, perform a detailed ROOT CAUSE ANALYSIS. Include:

**1. Probable Root Cause** (most likely explanation for this anomaly pattern)

**2. Signal Interaction Analysis** (how the top signals relate to each other and what their joint behavior suggests)

**3. Failure Mode Assessment** (what component or subsystem is likely affected)

**4. Historical Pattern Match** (how similar are the historical events listed, and what did they indicate)

**5. Recommended Investigation Path** (ordered checklist of 4-5 specific diagnostic steps for the on-site team)

**6. Risk Assessment** (estimated time to critical failure if unaddressed, confidence level)

Be specific to turbofan engine components (compressor, turbine, fan, combustor, cooling systems).
"""
        return await self.gemini.analyze(prompt)

    async def get_investigation_path(
        self,
        anomaly_result: Dict,
        contributing_signals: List[Dict],
    ) -> List[str]:
        """Generate a structured investigation checklist via Groq."""
        top_signals = [s["signal"] for s in contributing_signals[:5]]
        severity = anomaly_result.get("severity", "warning")

        prompt = f"""
Anomaly detected in industrial turbofan engine monitoring system.
Severity: {severity.upper()}
Top anomalous signals: {', '.join(top_signals)}
Anomaly score: {anomaly_result.get('anomaly_score', 0):.3f}

Generate exactly 5 investigation steps as a JSON array of strings.
Each step should be a specific, actionable diagnostic task.
Return ONLY valid JSON array, no other text.
Example format: ["Step 1: Check X", "Step 2: Measure Y", ...]
"""
        response = await self.groq.analyze(prompt)
        try:
            # Extract JSON array from response
            start = response.find("[")
            end = response.rfind("]") + 1
            if start >= 0 and end > start:
                steps = json.loads(response[start:end])
                return [str(s) for s in steps[:5]]
        except Exception as e:
            logger.warning(f"Failed to parse investigation steps: {e}")

        # Fallback generic steps
        return [
            f"1. Verify sensor calibration for {top_signals[0] if top_signals else 'primary sensors'}",
            "2. Check recent maintenance logs for related work",
            "3. Review operating condition changes in past 24 hours",
            "4. Inspect physical components associated with flagged sensors",
            "5. Cross-reference with manufacturer's degradation guidelines",
        ]

    async def get_full_explanation(
        self,
        anomaly_result: Dict,
        sensor_readings: Dict[str, float],
        contributing_signals: List[Dict],
        historical_similar: List[Dict],
    ) -> Dict[str, Any]:
        """Run all LLM analyses concurrently and return combined result."""
        # Run Groq (fast) and Gemini (deep) concurrently
        quick_alert_task = self.get_quick_alert(anomaly_result, sensor_readings, contributing_signals)
        root_cause_task = self.get_root_cause_analysis(
            anomaly_result, sensor_readings, contributing_signals, historical_similar
        )
        investigation_task = self.get_investigation_path(anomaly_result, contributing_signals)

        quick_alert, root_cause, investigation = await asyncio.gather(
            quick_alert_task, root_cause_task, investigation_task,
            return_exceptions=True,
        )

        return {
            "quick_alert": str(quick_alert) if not isinstance(quick_alert, Exception) else "Alert generation failed",
            "root_cause_analysis": str(root_cause) if not isinstance(root_cause, Exception) else "Analysis unavailable",
            "investigation_path": investigation if not isinstance(investigation, Exception) else [],
            "models_used": {
                "quick_alert": "Groq (Llama3-70b)" if self.groq.available else "Unavailable",
                "root_cause": "Gemini 1.5 Flash" if self.gemini.available else "Unavailable",
            },
            "llm_available": self.gemini.available or self.groq.available,
        }


# Singleton instance
_llm_service: Optional[LLMExplainabilityService] = None


def get_llm_service() -> LLMExplainabilityService:
    global _llm_service
    if _llm_service is None:
        _llm_service = LLMExplainabilityService()
    return _llm_service

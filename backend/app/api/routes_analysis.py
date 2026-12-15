import logging

from app.services.cloud_persistence import PERSISTENCE_ERRORS

from fastapi import APIRouter, HTTPException

from app.models.schemas import (
    AnalysisQuestionRequest,
    InsightReviewRequest,
)
from app.services.analysis_service import answer_dataset_question

from openai import OpenAIError
from app.services.insight_service import generate_insight_draft
from app.services.narrative_review_service import (
    generate_reviewed_insight,
    NarrativeReviewError,
)

from app.services.file_service import get_dataset_file_path
from app.services.profiling_service import profile_dataset
from app.services.llm_planning_service import create_llm_analysis_plan
from app.services.llm_execution_service import analyze_dataset_with_llm
from app.services.verified_analysis_store import (
    CachedAnalysisNotFound,
    get_verified_analysis,
    store_verified_analysis,
)
from app.services.analysis_history_service import (
    save_analysis_result,
)
from app.services.saved_report_service import (
    save_reviewed_report,
)
router = APIRouter(tags=["Analysis"])
logger = logging.getLogger(__name__)


@router.post("/analysis/plan")
def preview_llm_analysis_plan(
    request: AnalysisQuestionRequest,
):
    """
    Generates a structured LLM plan without executing it.
    """
    try:
        file_path = get_dataset_file_path(request.dataset_id)
        profile = profile_dataset(file_path)

        plan = create_llm_analysis_plan(
            question=request.question,
            profile=profile,
        )

        return {
            "dataset_id": request.dataset_id,
            "question": request.question,
            "planner": "openai",
            "analysis_plan": plan,
        }

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found.",
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )

    except OpenAIError:
        raise HTTPException(
            status_code=502,
            detail="AI planning service is unavailable.",
        )

    except PERSISTENCE_ERRORS as exc:
        raise HTTPException(503, "Dataset storage is unavailable.") from exc

    except RuntimeError:
        raise HTTPException(
            status_code=503,
            detail="AI planning service is not configured.",
        )

@router.post("/analysis/question")
def ask_dataset_question(request: AnalysisQuestionRequest):
    """
    Accepts a natural-language question and returns a computed pandas-based answer.
    """
    try:
        result = answer_dataset_question(
            dataset_id=request.dataset_id,
            question=request.question,
        )

        return result

    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    except PERSISTENCE_ERRORS as exc:
        raise HTTPException(503, "Dataset storage is unavailable.") from exc

    except Exception as e:
        logger.error("Rule-based analysis failed (%s).", type(e).__name__)
        raise HTTPException(500, "Analysis failed.") from e


@router.post("/analysis/execute")
def execute_llm_analysis(
    request: AnalysisQuestionRequest,
):
    """
    Generates a validated LLM plan and executes it
    through the existing pandas analysis engine.
    """
    try:
        result = analyze_dataset_with_llm(
            dataset_id=request.dataset_id,
            question=request.question,
        )

        evaluation = result.get("evaluation") or {}

        if evaluation.get("status") == "passed":
            analysis_id = store_verified_analysis(result)
            result["analysis_id"] = analysis_id

            # P5-02: Persist verified analysis.
            save_analysis_result(result)

        return result

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found.",
        )

    except PERSISTENCE_ERRORS as exc:
        raise HTTPException(
            status_code=503,
            detail="Persistent analysis storage is unavailable.",
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )

    except OpenAIError:
        raise HTTPException(
            status_code=502,
            detail="AI planning service is unavailable.",
        )

    except RuntimeError:
        raise HTTPException(
            status_code=503,
            detail="AI planning service is not configured.",
        )

@router.post("/analysis/insights/preview")
def preview_insight_draft(
    request: AnalysisQuestionRequest,
):
    """
    Generates an AI business insight draft
    using independently verified calculations.
    """
    try:
        return generate_insight_draft(
            dataset_id=request.dataset_id,
            question=request.question,
        )

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found.",
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )

    except OpenAIError:
        raise HTTPException(
            status_code=502,
            detail="AI insight generation is unavailable.",
        )

    except PERSISTENCE_ERRORS as exc:
        raise HTTPException(503, "Dataset storage is unavailable.") from exc

    except RuntimeError:
        raise HTTPException(
            status_code=503,
            detail="AI insight service is not configured.",
        )

    except ArithmeticError:
        raise HTTPException(
            status_code=500,
            detail="Independent calculation verification failed.",
        )


@router.post("/analysis/insights/review")
def review_generated_insight(
    request: InsightReviewRequest,
):
    """
    Generates an evidence-grounded insight,
    verifies structured facts, and reviews
    the free-text narrative.
    """
    try:
        if request.analysis_id is None:
            return generate_reviewed_insight(
                dataset_id=request.dataset_id,
                question=request.question,
            )

        analysis = get_verified_analysis(
            analysis_id=request.analysis_id,
            dataset_id=request.dataset_id,
            question=request.question,
        )

        result = generate_reviewed_insight(
            dataset_id=request.dataset_id,
            question=request.question,
            verified_analysis=analysis,
        )

        result["analysis_id"] = request.analysis_id

        # P5-04: Save the complete server-generated
        # review as an unpublished report snapshot.
        report_id = save_reviewed_report(result)
        result["report_id"] = report_id

        return result

    except CachedAnalysisNotFound as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Dataset not found.",
        )

    except PERSISTENCE_ERRORS as exc:
        raise HTTPException(
            status_code=503,
            detail="Saved report storage is unavailable.",
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )

    except NarrativeReviewError:
        raise HTTPException(
            status_code=502,
            detail=(
                "AI narrative review returned "
                "an invalid result."
            ),
        )

    except OpenAIError:
        raise HTTPException(
            status_code=502,
            detail=(
                "AI narrative review service "
                "is unavailable."
            ),
        )

    except RuntimeError:
        raise HTTPException(
            status_code=503,
            detail=(
                "AI narrative review service "
                "is not configured."
            ),
        )

    except ArithmeticError:
        raise HTTPException(
            status_code=500,
            detail=(
                "Independent calculation "
                "verification failed."
            ),
        )

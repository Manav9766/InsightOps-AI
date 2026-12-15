
import { useEffect, useRef, useState } from "react";

import DatasetUpload from "./components/DatasetUpload";
import DatasetProfile from "./components/DatasetProfile";
import DatasetPreview from "./components/DatasetPreview";
import SuggestedQuestions from "./components/SuggestedQuestions";
import QuestionBox from "./components/QuestionBox";
import AnalysisResult from "./components/AnalysisResult";
import InsightReviewPanel from "./components/InsightReviewPanel";
import AnalysisHistory from "./components/AnalysisHistory";
import SavedBusinessReports from "./components/SavedBusinessReports";

import {
  askDatasetQuestion,
  getCapabilities,
  reviewDatasetInsight,
  getAnalysisError,
} from "./api/client";


function App() {
  const [dataset, setDataset] = useState(null);
  const [profile, setProfile] = useState(null);

  const [question, setQuestion] = useState("");
  const [plannerMode, setPlannerMode] = useState("rule");
  const [aiAvailable, setAiAvailable] = useState(false);

  const [analysisResult, setAnalysisResult] = useState(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [error, setError] = useState("");

  const [insightReview, setInsightReview] = useState(null);
  const [isReviewing, setIsReviewing] = useState(false);
  const [insightError, setInsightError] = useState("");
  const [reportsRefreshToken, setReportsRefreshToken] = useState(0);
  const [historyRefreshToken, setHistoryRefreshToken] = useState(0);

  const insightRequest = useRef(null);
  const activeRequest = useRef(null);


  useEffect(() => {
    const capabilitiesRequest = new AbortController();
    getCapabilities(capabilitiesRequest.signal)
      .then((capabilities) => {
        if (!capabilitiesRequest.signal.aborted) {
          setAiAvailable(capabilities.ai_planner === true);
        }
      })
      .catch(() => {
        // A missing capability response never enables paid calls.
      });

    return () => {
      capabilitiesRequest.abort();
      activeRequest.current?.abort();
      insightRequest.current?.abort();
    };
  }, []);


  function cancelActiveInsightReview() {
    insightRequest.current?.abort();

    insightRequest.current = null;

    setIsReviewing(false);
    setInsightReview(null);
    setInsightError("");
  }


  function cancelActiveAnalysis() {
    cancelActiveInsightReview();

    activeRequest.current?.abort();
    activeRequest.current = null;
    setIsAnalyzing(false);
  }


  function handleUploadSuccess(uploadResponse) {
    cancelActiveAnalysis();

    setDataset(uploadResponse.dataset);
    setProfile(uploadResponse.profile);

    setAnalysisResult(null);
    setError("");

    const metricColumns =
      uploadResponse.profile?.metric_columns || [];

    const categoricalColumns =
      uploadResponse.profile?.categorical_columns || [];

    const primaryMetric =
      metricColumns.includes("revenue")
        ? "revenue"
        : metricColumns[0];

    const primaryCategory =
      categoricalColumns.includes("region")
        ? "region"
        : categoricalColumns[0];

    if (primaryMetric && primaryCategory) {
      setQuestion(
        `Which ${primaryCategory} has the highest ${primaryMetric}?`
      );
    } else if (primaryMetric) {
      setQuestion(`What is the total ${primaryMetric}?`);
    } else {
      setQuestion("Give me a summary of this dataset");
    }
  }


  function handleQuestionChange(newQuestion) {
    cancelActiveAnalysis();

    setQuestion(newQuestion);
    setAnalysisResult(null);
    setError("");
  }


  function handlePlannerModeChange(newMode) {
    if (isAnalyzing || (newMode === "ai" && !aiAvailable)) return;

    cancelActiveInsightReview();

    setPlannerMode(newMode);
    setAnalysisResult(null);
    setError("");
  }


  async function handleAnalyze() {
    if (isAnalyzing) return;

    if (!dataset?.dataset_id) {
      setError("Please upload a dataset first.");
      return;
    }

    if (!question.trim()) {
      setError("Please enter a question.");
      return;
    }

    cancelActiveInsightReview();

    const controller = new AbortController();
    activeRequest.current = controller;

    setIsAnalyzing(true);
    setError("");
    setAnalysisResult(null);

    try {
      const result = await askDatasetQuestion(
        dataset.dataset_id,
        question.trim(),
        plannerMode,
        controller.signal
      );

      if (activeRequest.current === controller) {
        setAnalysisResult(result);
        if (result.analysis_id) setHistoryRefreshToken((value) => value + 1);
      }

    } catch (err) {
      if (
        !controller.signal.aborted &&
        activeRequest.current === controller
      ) {
        setError(getAnalysisError(err));
      }

    } finally {
      if (activeRequest.current === controller) {
        activeRequest.current = null;
        setIsAnalyzing(false);
      }
    }
  }


  const supportedInsightTypes = [
    "groupby_aggregation_desc",
    "groupby_aggregation_asc",
    "time_trend",
    "correlation",
  ];

  const canReviewInsight =
    Boolean(analysisResult?.analysis_id) &&
    plannerMode === "ai" &&
    analysisResult.evaluation?.status === "passed" &&
    supportedInsightTypes.includes(
      analysisResult.analysis_plan?.analysis_type
    );


  async function handleReviewInsight() {
    if (!canReviewInsight || isReviewing) {
      return;
    }

    const controller = new AbortController();

    insightRequest.current = controller;

    setIsReviewing(true);
    setInsightError("");
    setInsightReview(null);

    const expectedAnalysisId = analysisResult.analysis_id;

    try {
      const result = await reviewDatasetInsight(
        dataset.dataset_id,
        question.trim(),
        expectedAnalysisId,
        controller.signal
      );

      if (insightRequest.current === controller) {
        if (result.analysis_id !== expectedAnalysisId) {
          setInsightError(
            "The reviewed insight does not match the " +
            "displayed analysis. Please analyze again."
          );

          return;
        }

        setInsightReview(result);

        if (result.report_id) {
          setReportsRefreshToken((previous) => previous + 1);
        } else {
          setInsightError(
            "The insight was reviewed, but the server did not return a saved report ID."
          );
        }
      }

    } catch (err) {
      if (
        !controller.signal.aborted &&
        insightRequest.current === controller
      ) {
        setInsightError(getAnalysisError(err));
      }

    } finally {
      if (insightRequest.current === controller) {
        insightRequest.current = null;
        setIsReviewing(false);
      }
    }
  }


  return (
    <main className="app-container">
      <header className="hero">
        <p className="eyebrow">InsightOps AI</p>

        <h1>
          CSV analysis you can check
        </h1>

        <p>
          Ask a business question and see the pandas result,
          supporting rows, and calculation behind the answer.
        </p>
      </header>

      <DatasetUpload
        onUploadSuccess={handleUploadSuccess}
      />

      <DatasetProfile
        dataset={dataset}
        profile={profile}
      />

      <DatasetPreview
        rows={profile?.preview_rows}
      />

      <SuggestedQuestions
        profile={profile}
        onSelectQuestion={handleQuestionChange}
      />

      <QuestionBox
        datasetId={dataset?.dataset_id}
        question={question}
        setQuestion={handleQuestionChange}
        plannerMode={plannerMode}
        aiAvailable={aiAvailable}
        setPlannerMode={handlePlannerModeChange}
        onAnalyze={handleAnalyze}
        isAnalyzing={isAnalyzing}
        error={error}
      />

      <AnalysisResult
        result={analysisResult}
      />

      <InsightReviewPanel
        analysisReady={Boolean(analysisResult)}
        enabled={canReviewInsight}
        loading={isReviewing}
        review={insightReview}
        error={insightError}
        onReview={handleReviewInsight}
      />

      <AnalysisHistory refreshToken={historyRefreshToken} />

      <SavedBusinessReports refreshToken={reportsRefreshToken} />
    </main>
  );
}

export default App;


import { useState } from "react";
import { ArrowLeftRight, Database, Sparkles } from "lucide-react";
import { compareChat, type ChatResponse } from "../lib/api";
import { MemoryChip } from "./MemoryChip";

type ComparisonResults = {
  withMemory: ChatResponse | null;
  withoutMemory: ChatResponse | null;
};

export function ChatCompare() {
  const [question, setQuestion] = useState(
    "Did we have any previous problems with access control, and are they resolved?"
  );
  const [results, setResults] = useState<ComparisonResults>({
    withMemory: null,
    withoutMemory: null
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleCompare() {
    const trimmedQuestion = question.trim();

    if (!trimmedQuestion || loading) return;

    if (trimmedQuestion.length > 2000) {
      setError("Please keep your question within 2,000 characters.");
      return;
    }

    setLoading(true);
    setError("");
    setResults({ withMemory: null, withoutMemory: null });

    try {
      const response = await compareChat(trimmedQuestion);

      setResults({
        withMemory: response.withMemory,
        withoutMemory: response.withoutMemory
      });
    } catch {
setResults({ withMemory: null, withoutMemory: null });
      setError(
        "Comparison unavailable. The comparison service may be temporarily unavailable. Please try again."      );
    } finally {
      setLoading(false);
    }
  }

  function renderPane(
    title: string,
    description: string,
    response: ChatResponse | null,
    memoryEnabled: boolean
  ) {
    return (
      <article className="compare-pane">
        <div className="compare-pane-header">
          <div>
            <span className="compare-pane-eyebrow">
              {memoryEnabled ? "MEMORY ENABLED" : "MEMORY DISABLED"}
            </span>
            <h3>{title}</h3>
            <p>{description}</p>
          </div>
          <span className={`compare-indicator ${memoryEnabled ? "enabled" : "disabled"}`}>
            {memoryEnabled ? "ON" : "OFF"}
          </span>
        </div>

        {loading && !response ? (
          <div className="compare-skeleton" aria-label="Loading answer">
            <span />
            <span />
            <span />
            <span />
          </div>
        ) : response ? (
          <>
            <div className="compare-answer">{response.answer}</div>

            <div className="compare-provenance">
              <div className="memories-label">
                <Database size={11} />
                {response.memoriesUsed.length} memory record
                {response.memoriesUsed.length !== 1 ? "s" : ""} used
              </div>

              {response.memoriesUsed.length > 0 ? (
                <div className="memory-chips">
                  {response.memoriesUsed.map(memory => (
                    <MemoryChip key={memory.id} memory={memory} />
                  ))}
                </div>
              ) : (
                <p className="compare-empty">
                  {memoryEnabled
                    ? "No relevant memories were found for this question."
                    : "No historical audit memories were used in this answer."}
                </p>
              )}
            </div>
          </>
        ) : (
          <div className="compare-placeholder">
            {loading ? "Waiting for answer..." : "Your answer will appear here."}
          </div>
        )}
      </article>
    );
  }

  return (
    <section className="panel compare-panel">
      <div className="compare-heading">
        <div className="compare-heading-icon">
          <ArrowLeftRight size={19} />
        </div>
        <div>
          <span className="compare-eyebrow">MEMORY EXPERIMENT</span>
          <h2>Compare AI responses</h2>
          <p>Ask the same question with memory enabled and disabled.</p>
        </div>
      </div>

      <div className="compare-question">
        <label htmlFor="compare-question-input">Your question</label>
        <textarea
          id="compare-question-input"
          value={question}
          onChange={event => setQuestion(event.target.value)}
          maxLength={2500}
          rows={3}
          placeholder="Ask about a previous audit finding..."
        />
        <div className="compare-question-footer">
          <span>{question.length}/2,000 characters</span>
          <button
            type="button"
            className="compare-run-btn"
            onClick={handleCompare}
            disabled={!question.trim() || loading || question.length > 2000}
          >
            <Sparkles size={15} />
            {loading ? "Comparing..." : "Compare responses"}
          </button>
        </div>
      </div>

      {error && (
        <div className="compare-error" role="alert">
          {error}
        </div>
      )}

      <div className="compare-results" aria-live="polite">
        {renderPane(
          "Without memory",
          "Uses the current question without historical memory.",
          results.withoutMemory,
          false
        )}
        {renderPane(
          "With memory",
          "Can use relevant context from previous audits.",
          results.withMemory,
          true
        )}
      </div>
    </section>
  );
}

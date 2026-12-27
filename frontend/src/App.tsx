import { useEffect, useRef, useState, type FormEvent } from 'react'
import { ArrowUp, Bot, FileText, Plus, Sparkles } from 'lucide-react'
import type { ChatMessage, ChatResponse } from './types/chat'
import Login from "./components/Login";
import { useMsal } from "@azure/msal-react";
import { InteractionRequiredAuthError } from "@azure/msal-browser";
import { apiRequest } from "./authConfig";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
const suggestions = [
  'What is the annual leave policy?',
  'What are the remote work guidelines?',
  'What do you remember about me?',
]

function AssistantDetails({ result }: { result: ChatResponse }) {
  const rag = result.rag_metrics

  const formatMs = (value: unknown) =>
    `${Math.round(Number(value) || 0)} ms`

  return (
    <div className="answer-details">
      <div className={`intent-badge intent-${result.intent.toLowerCase()}`}>
        {result.intent}
      </div>

      {result.sources.length > 0 && (
        <section>
          <h3>Sources</h3>
          <div className="source-list">
            {result.sources.map((source, index) => (
              <span
                className="source"
                key={`${source.file_name}-${source.page_number}-${source.chunk_number}-${index}`}
              >
                <FileText size={14} />
                {source.file_name || 'Document'}
                {source.page_number != null ? ` · Page ${source.page_number}` : ''}
                {source.chunk_number != null ? ` · Chunk ${source.chunk_number}` : ''}
              </span>
            ))}
          </div>
        </section>
      )}

      {result.rewritten_query && (
        <details>
          <summary>Show rewritten search query</summary>
          <p>{result.rewritten_query}</p>
        </details>
      )}

      {result.contexts.length > 0 && (
        <details>
          <summary>Show retrieved context ({result.contexts.length})</summary>
          <div className="context-list">
            {result.contexts.map((context, index) => (
              <p key={index}>{context}</p>
            ))}
          </div>
        </details>
      )}

      <details>
        <summary>Show performance metrics</summary>
        <div className="metrics">
          <span>
            Total RAG time
            <strong>{formatMs(rag.total_rag_latency_ms)}</strong>
          </span>

          <span>
            Intent classification time
            <strong>{formatMs(rag.classification_latency_ms)}</strong>
          </span>

          <span>
            Retrieval time
            <strong>{formatMs(rag.retrieval_latency_ms)}</strong>
          </span>

          <span>
            Query rewrite time
            <strong>{formatMs(rag.query_rewrite_latency_ms)}</strong>
          </span>

          <span>
            Answer generation time
            <strong>{formatMs(rag.answer_generation_latency_ms)}</strong>
          </span>

          <span>
            Total LLM time
            <strong>{formatMs(rag.response_latency_ms)}</strong>
          </span>

          <span>
            Retrieved chunks
            <strong>{rag.retrieved_count}</strong>
          </span>

          <span>
            Reported input tokens
            <strong>{rag.input_tokens}</strong>
          </span>

          <span>
            Reported output tokens
            <strong>{rag.output_tokens}</strong>
          </span>

          <span>
            Total reported tokens
            <strong>{rag.total_tokens}</strong>
          </span>
        </div>
      </details>
    </div>
  )
}

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [conversationId, setConversationId] = useState<string | null>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const bottomRef = useRef<HTMLDivElement>(null)

  const { instance, accounts } = useMsal();
  const account = accounts[0];

  useEffect(() => {
    bottomRef.current?.scrollIntoView({
      behavior: 'smooth',
    })
  }, [messages, loading])

  async function sendQuestion(value = question) {
    const cleanQuestion = value.trim()
    if (!cleanQuestion || loading) return

    setMessages(current => [...current, { id: crypto.randomUUID(), role: 'user', content: cleanQuestion }])
    setQuestion('')
    setError('')
    setLoading(true)

    try {
      if (!account) {
        setError("Please sign in with Microsoft before sending a message.");
        return;
      }

      try {
        // Step 1: Obtain an access token for the backend API.
        let accessToken: string;

        try {
          const tokenResponse = await instance.acquireTokenSilent({
            ...apiRequest,
            account,
          });

          accessToken = tokenResponse.accessToken;
        } catch (error) {
          if (error instanceof InteractionRequiredAuthError) {
            // Redirect to Microsoft if interactive authentication is required.
            await instance.acquireTokenRedirect({
              ...apiRequest,
              account,
            });
            return;
          }

          throw error;
        }

        // Step 2: Call FastAPI with the access token.
        const response = await fetch(`${API_BASE_URL}/api/v1/chat`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${accessToken}`,
          },
          body: JSON.stringify({
            question: cleanQuestion,
            conversation_id: conversationId,
          }),
        });

        if (!response.ok) {
          let message = `Request failed (${response.status})`;

          try {
            const body = await response.json();
            if (body.detail) message = body.detail;
          } catch {
            // Keep the HTTP status message.
          }

          throw new Error(message);
        }

        const result = await response.json() as ChatResponse;

        setConversationId(result.conversation_id);

        setMessages(current => [
          ...current,
          {
            id: crypto.randomUUID(),
            role: "assistant",
            content: result.answer,
            result,
          },
        ]);
      } catch (err) {
        const message = err instanceof Error
          ? err.message
          : "Unable to reach the API.";

        setError(message);
      } finally {
        setLoading(false);
        inputRef.current?.focus();
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Unable to reach the API.'
      setError(message)
    } finally {
      setLoading(false)
      inputRef.current?.focus()
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void sendQuestion()
  }

  function newChat() {
    setMessages([])
    setQuestion('')
    setError('')
    setConversationId(null)
  }

  return (
    <main className="app">
      <header className="header">
        <div className="brand"><span className="brand-icon"><Bot size={19} /></span><div><strong>Knowledge Assistant</strong><small>Ask questions about your documents</small></div></div>
        <button className="new-chat" onClick={newChat} disabled={loading}><Plus size={16} /> New chat</button>
        <Login />
      </header>

      <section className="conversation">
        {messages.length === 0 ? (
          <div className="welcome">
            <div className="welcome-icon"><Sparkles size={22} /></div>
            <h1>How can I help you?</h1>
            <p>Ask questions about your documents or what I've learned about you.</p>
            <div className="suggestions">
              {suggestions.map(item => <button key={item} onClick={() => void sendQuestion(item)} disabled={loading}>{item}</button>)}
            </div>
          </div>
        ) : (
          <div className="messages">
            {messages.map(message => (
              <article className={`message ${message.role}`} key={message.id}>
                {message.role === 'assistant' && <span className="assistant-icon"><Bot size={17} /></span>}
                <div className="message-content">
                  {message.role === 'user' ? <p>{message.content}</p> : <>
                    <p className="answer">{message.content}</p>
                    {message.result && <AssistantDetails result={message.result} />}
                  </>}
                </div>
              </article>
            ))}
            {loading && (
              <div className="loading">
                <span className="loader" />
                Understanding your question and preparing an answer…
              </div>
            )}
            {error && <div className="error">{error}</div>}
            <div ref={bottomRef} />
          </div>
        )}
      </section>

      <footer className="composer-area">
        <form className="composer" onSubmit={submit}>
          <textarea
            ref={inputRef}
            value={question}
            onChange={event => setQuestion(event.target.value)}
            onKeyDown={event => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); void sendQuestion() } }}
            placeholder="Ask about your documents or what I remember about you..."
            rows={1}
            maxLength={8000}
            disabled={loading}
          />
          <button type="submit" aria-label="Send question" disabled={!question.trim() || loading}><ArrowUp size={19} /></button>
        </form>
        <p className="disclaimer">AI responses may be inaccurate. Check the cited source for important information.</p>
      </footer>
    </main>
  )
}

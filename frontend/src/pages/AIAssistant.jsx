import { useState } from 'react';
import { askAssistant, FEEDBACK_URL, sendFeedback } from '../services/api';

const EXAMPLES = [
    'When is the best time to visit Ladakh?',
    'What should I avoid doing in Varanasi?',
    'Is rafting possible in Rishikesh in August?',
    'What is the visa process for Japan?',
];

const AIAssistant = () => {
    const [question, setQuestion] = useState('');
    const [history, setHistory] = useState([]);
    const [loading, setLoading] = useState(false);
    const [votes, setVotes] = useState({});

    const vote = async (key, item, value) => {
        setVotes((v) => ({ ...v, [key]: value }));
        try {
            await sendFeedback({ ...item, vote: value });
        } catch {
            setVotes((v) => ({ ...v, [key]: 'failed' }));
        }
    };

    const ask = async (text) => {
        const q = (text ?? question).trim();
        if (!q || loading) return;
        setQuestion('');
        setLoading(true);
        try {
            const result = await askAssistant(q);
            setHistory((h) => [{ question: q, ...result }, ...h]);
        } catch (error) {
            const message = error.response?.data?.error || 'Could not reach the assistant. Please try again.';
            setHistory((h) => [{ question: q, answer: message, error: true }, ...h]);
        } finally {
            setLoading(false);
        }
    };

    return (
        <section className="assistant">
            <h1>Ask YatraAI</h1>
            <p className="muted lead">
                Answers come only from our destination data. If the data doesn&apos;t say, the assistant says so
                instead of guessing.
            </p>

            <form className="ask" onSubmit={(e) => { e.preventDefault(); ask(); }}>
                <input
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    placeholder="e.g. Is Ladakh safe in June?"
                    maxLength={500}
                />
                <button type="submit" disabled={loading || question.trim().length < 3}>
                    {loading ? 'Thinking…' : 'Ask'}
                </button>
            </form>

            <div className="chips">
                {EXAMPLES.map((ex) => (
                    <button key={ex} className="chip" onClick={() => ask(ex)} disabled={loading}>{ex}</button>
                ))}
            </div>

            <div className="answers">
                {history.map((item, i) => {
                    const key = history.length - i;
                    return (
                    <article key={key} className="card answer">
                        <p className="q">{item.question}</p>
                        <p>{item.answer}</p>
                        {!item.error && (
                            <div className="meta">
                                <span className={item.grounded ? 'badge ok' : 'badge warn'}>
                                    {item.grounded ? 'Grounded in data' : 'Not in knowledge base'}
                                </span>
                                {item.sources?.length > 0 && (
                                    <span className="muted">Sources: {item.sources.join(', ')}</span>
                                )}
                                {FEEDBACK_URL && (
                                    <span className="feedback">
                                        {votes[key] === 'failed' ? (
                                            <span className="muted">Feedback not sent</span>
                                        ) : votes[key] ? (
                                            <span className="muted">Thanks</span>
                                        ) : (
                                            <>
                                                <button className="chip" aria-label="Helpful" onClick={() => vote(key, item, 'up')}>👍</button>
                                                <button className="chip" aria-label="Not helpful" onClick={() => vote(key, item, 'down')}>👎</button>
                                            </>
                                        )}
                                    </span>
                                )}
                            </div>
                        )}
                    </article>
                    );
                })}
            </div>
        </section>
    );
};

export default AIAssistant;

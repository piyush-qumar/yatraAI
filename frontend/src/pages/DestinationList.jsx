import { useEffect, useState } from 'react';
import { fetchDestinations } from '../services/api';

const PAGE_SIZE = 6;
const TERRAINS = ['HIMALAYAN', 'COASTAL', 'FOREST', 'DESERT', 'PLAINS'];

const titleCase = (s) => s.charAt(0) + s.slice(1).toLowerCase();

const DestinationCard = ({ destination }) => {
    const [open, setOpen] = useState(false);
    return (
        <article className="card">
            <div className="card-head">
                <h3>{destination.name}</h3>
                <span className={`badge terrain-${destination.terrain?.toLowerCase()}`}>
                    {titleCase(destination.terrain || '')}
                </span>
            </div>
            <p className="muted">{destination.region}</p>
            <dl className="facts">
                {destination.bestMonths?.length > 0 && (
                    <div><dt>Best time</dt><dd>{destination.bestMonths.join(', ')}</dd></div>
                )}
                {destination.averageCostPerDay != null && (
                    <div><dt>Avg / day</dt><dd>₹{destination.averageCostPerDay.toLocaleString('en-IN')}</dd></div>
                )}
            </dl>
            {destination.aiSummary && (
                <div className="summary">
                    <p className={open ? '' : 'clamp'}>{destination.aiSummary}</p>
                    <button className="link" onClick={() => setOpen(!open)}>
                        {open ? 'Show less' : 'Read AI summary'}
                    </button>
                </div>
            )}
        </article>
    );
};

const DestinationList = () => {
    const [destinations, setDestinations] = useState([]);
    const [terrain, setTerrain] = useState('');
    const [page, setPage] = useState(1);
    const [totalPages, setTotalPages] = useState(1);
    const [status, setStatus] = useState('loading');

    useEffect(() => {
        let cancelled = false;
        const params = { page, limit: PAGE_SIZE, ...(terrain && { terrain }) };
        fetchDestinations(params)
            .then((res) => {
                if (cancelled) return;
                setDestinations(res.data || []);
                setTotalPages(res.totalPages || 1);
                setStatus('ready');
            })
            .catch(() => !cancelled && setStatus('error'));
        return () => { cancelled = true; };
    }, [terrain, page]);

    const selectTerrain = (value) => {
        setPage(1);
        setTerrain(value);
    };

    return (
        <section>
            <h1>Explore India</h1>
            <p className="muted lead">Curated destinations with AI-written summaries grounded in our data.</p>

            <div className="chips">
                <button className={terrain === '' ? 'chip active' : 'chip'} onClick={() => selectTerrain('')}>All</button>
                {TERRAINS.map((t) => (
                    <button key={t} className={terrain === t ? 'chip active' : 'chip'} onClick={() => selectTerrain(t)}>
                        {titleCase(t)}
                    </button>
                ))}
            </div>

            {status === 'error' && <p className="error">Could not reach the backend. Is it running on port 9090?</p>}
            {status === 'ready' && destinations.length === 0 && (
                <p className="muted">No destinations yet. Run <code>npm run seed</code> in the backend.</p>
            )}

            <div className="grid">
                {destinations.map((d) => <DestinationCard key={d._id} destination={d} />)}
            </div>

            {totalPages > 1 && (
                <div className="pager">
                    <button onClick={() => setPage((p) => p - 1)} disabled={page === 1}>← Previous</button>
                    <span>Page {page} of {totalPages}</span>
                    <button onClick={() => setPage((p) => p + 1)} disabled={page >= totalPages}>Next →</button>
                </div>
            )}
        </section>
    );
};

export default DestinationList;

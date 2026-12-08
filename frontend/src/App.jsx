import { BrowserRouter, NavLink, Route, Routes } from 'react-router-dom';
import DestinationList from './pages/DestinationList';
import AIAssistant from './pages/AIAssistant';

function App() {
  return (
    <BrowserRouter>
      <header className="nav">
        <span className="brand">Yatra<span>AI</span></span>
        <nav>
          <NavLink to="/" end>Destinations</NavLink>
          <NavLink to="/ai">Ask AI</NavLink>
        </nav>
      </header>
      <main className="container">
        <Routes>
          <Route path="/" element={<DestinationList />} />
          <Route path="/ai" element={<AIAssistant />} />
        </Routes>
      </main>
    </BrowserRouter>
  );
}

export default App;

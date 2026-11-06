import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom'
import HeroSection from './components/HeroSection'
import { ChatContainer } from './components/chat/ChatContainer'
import { DocumentsPage } from './components/documents/DocumentsPage'
import './App.css'

function App() {
  return (
    <Router>
      <Routes>
        <Route path="/" element={<HeroSection />} />
        <Route path="/chat" element={<ChatContainer />} />
        <Route path="/documents" element={<DocumentsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Router>
  )
}

export default App

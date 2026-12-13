import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import './index.css';
import { LogicGuidePage } from './components/LogicGuidePage';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <LogicGuidePage />
  </StrictMode>
);

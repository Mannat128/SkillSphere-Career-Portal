import React, { useEffect, useMemo, useState } from 'react';
import { Code2, CheckCircle2, Terminal, Save, RotateCcw, Lightbulb } from 'lucide-react';

const EXERCISES = [
  { id: 'even', title: 'Complete the even-number logic', topic: 'Conditionals', language: 'Python', level: 'Beginner', type: 'Fill in the Code', prompt: 'Complete the missing value so the function correctly identifies even numbers.', before: 'def is_even(number):\\n    return number % 2 == ', after: '0', answer: '0', options: ['0', '1', '2', 'number'], explanation: 'An even number has remainder 0 when divided by 2.' },
  { id: 'loop', title: 'Predict the loop output', topic: 'Loops', language: 'Python', level: 'Beginner', type: 'Predict the Output', prompt: 'What does this code print?', code: 'total = 0\\nfor value in [1, 2, 3]:\\n    total += value\\nprint(total)', options: ['3', '5', '6', '123'], answer: '6', explanation: 'The loop adds 1 + 2 + 3, so the final total is 6.' },
  { id: 'debug', title: 'Find the off-by-one bug', topic: 'Arrays', language: 'Python', level: 'Intermediate', type: 'Debugging', prompt: 'This loop should visit every item in the list. Which change fixes it?', code: 'items = [10, 20, 30]\\nfor i in range(1, len(items)):\\n    print(items[i])', options: ['Use range(0, len(items))', 'Use range(1, len(items) - 1)', 'Use range(len(items) + 1)', 'No change needed'], answer: 'Use range(0, len(items))', explanation: 'Python lists are zero-indexed. Starting at 1 skips the first element.' }
];

const DRAFT_KEY = 'skillsphere_coding_draft';
const STARTER_CODE = 'def solve(nums):\\n    # Write your solution here\\n    pass';

export default function CodingPlayground() {
  const [kind, setKind] = useState('All');
  const [index, setIndex] = useState(0);
  const [choice, setChoice] = useState('');
  const [checked, setChecked] = useState(false);
  const [language, setLanguage] = useState('Python');
  const [topic, setTopic] = useState('Arrays & Strings');
  const [level, setLevel] = useState('Beginner');
  const [code, setCode] = useState(STARTER_CODE);
  const [saved, setSaved] = useState(false);

  const filtered = useMemo(
    () => EXERCISES.filter((item) => kind === 'All' || item.type === kind),
    [kind]
  );
  const exercise = filtered[index] || filtered[0];

  useEffect(() => {
    try {
      const draft = JSON.parse(localStorage.getItem(DRAFT_KEY) || 'null');
      if (draft && typeof draft === 'object') {
        if (typeof draft.language === 'string') setLanguage(draft.language);
        if (typeof draft.topic === 'string') setTopic(draft.topic);
        if (typeof draft.level === 'string') setLevel(draft.level);
        if (typeof draft.code === 'string') setCode(draft.code);
      }
    } catch {
      localStorage.removeItem(DRAFT_KEY);
    }
  }, []);

  const selectKind = (value) => {
    setKind(value);
    setIndex(0);
    setChoice('');
    setChecked(false);
  };

  const next = () => {
    setIndex((current) => (current + 1) % filtered.length);
    setChoice('');
    setChecked(false);
  };

  const saveDraft = () => {
    try {
      localStorage.setItem(DRAFT_KEY, JSON.stringify({ language, topic, level, code }));
      setSaved(true);
    } catch {
      setSaved(false);
    }
  };

  const correct = choice === exercise.answer;

  return (
    <div style={{ display: 'grid', gap: 22 }}>
      <header className="page-header">
        <div>
          <h2 className="page-title" style={{ display: 'flex', alignItems: 'center', gap: 10 }}><Code2 size={27} /> Coding Playground</h2>
          <p className="page-subtitle">Build coding confidence with logic exercises, debugging and hands-on problem solving.</p>
        </div>
      </header>

      <section className="card" style={{ padding: 20 }}>
        <div style={{ display: 'flex', gap: 9, flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between' }}>
          <div><strong>Practice by question type</strong><p style={{ margin: '5px 0 0', color: 'var(--text-muted)', fontSize: 13 }}>Choose a challenge and learn one concept at a time.</p></div>
          <select aria-label="Question type" className="form-control" style={{ maxWidth: 220 }} value={kind} onChange={(event) => selectKind(event.target.value)}>
            <option>All</option><option>Fill in the Code</option><option>Predict the Output</option><option>Debugging</option>
          </select>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 16 }}>
          {['Fill in the Code', 'Predict the Output', 'Debugging'].map((value) => (
            <button key={value} type="button" className={kind === value ? 'btn btn-primary' : 'btn btn-outline'} onClick={() => selectKind(value)}>{value}</button>
          ))}
        </div>
      </section>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1.5fr) minmax(260px,0.8fr)', gap: 20, alignItems: 'start' }}>
        <section className="card" style={{ padding: 24 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap', marginBottom: 18 }}>
            <span className="badge badge-peach">{exercise.type}</span>
            <span style={{ fontSize: 13, color: 'var(--text-muted)' }}>{exercise.language} · {exercise.level} · {exercise.topic}</span>
          </div>
          <h3 style={{ fontSize: 20, margin: '0 0 8px' }}>{exercise.title}</h3>
          <p style={{ color: 'var(--text-secondary)', lineHeight: 1.6 }}>{exercise.prompt}</p>
          <pre style={{ background: '#111827', color: '#e5e7eb', padding: 18, borderRadius: 12, overflowX: 'auto', lineHeight: 1.8 }}>
            {exercise.before ? <>{exercise.before}<span style={{ background: '#854d0e', color: '#fff', padding: '2px 8px', borderRadius: 5 }}>____</span>{exercise.after}</> : exercise.code}
          </pre>
          <div style={{ display: 'grid', gap: 9, marginTop: 18 }}>
            {exercise.options.map((option) => (
              <button key={option} type="button" onClick={() => { setChoice(option); setChecked(false); }} className="btn btn-outline" aria-pressed={choice === option}
                style={{ textAlign: 'left', justifyContent: 'flex-start', borderColor: choice === option ? 'var(--primary-powder-blue-dark)' : 'var(--border-soft)', background: choice === option ? 'var(--primary-powder-blue-light)' : 'transparent' }}>
                {option}
              </button>
            ))}
          </div>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginTop: 20 }}>
            <button type="button" className="btn btn-primary" disabled={!choice} onClick={() => setChecked(true)}>Check answer</button>
            <button type="button" className="btn btn-outline" onClick={next}>Next challenge</button>
          </div>
          {checked && <div role="status" style={{ marginTop: 16, padding: 14, borderRadius: 10, background: correct ? 'var(--success-bg)' : 'var(--danger-bg)', color: correct ? 'var(--success)' : 'var(--danger)' }}>
            <strong>{correct ? 'Correct!' : 'Not quite — try again.'}</strong>
            {correct && <p style={{ margin: '6px 0 0', color: 'var(--text-primary)' }}>{exercise.explanation}</p>}
          </div>}
        </section>

        <aside className="card" style={{ padding: 20 }}>
          <h3 style={{ display: 'flex', alignItems: 'center', gap: 8, marginTop: 0 }}><Lightbulb size={19} /> Learning tips</h3>
          <ul style={{ paddingLeft: 19, color: 'var(--text-secondary)', lineHeight: 1.8, fontSize: 14 }}>
            <li>Read the problem carefully before coding.</li><li>Think about edge cases, not only the sample.</li><li>Explain why your solution works.</li><li>Review the explanation after checking.</li>
          </ul>
          <div style={{ borderTop: '1px solid var(--border-soft)', paddingTop: 16, marginTop: 16 }}>
            <strong>Coding workspace settings</strong>
            <label style={{ display: 'block', fontSize: 13, margin: '12px 0 5px' }}>Language</label>
            <select className="form-control" value={language} onChange={(event) => { setLanguage(event.target.value); setSaved(false); }}>
              {['Python', 'Java', 'C', 'C++', 'JavaScript', 'TypeScript', 'SQL'].map((value) => <option key={value}>{value}</option>)}
            </select>
            <label style={{ display: 'block', fontSize: 13, margin: '12px 0 5px' }}>Topic</label>
            <input className="form-control" value={topic} onChange={(event) => { setTopic(event.target.value); setSaved(false); }} placeholder="e.g. Recursion, SQL joins" />
            <label style={{ display: 'block', fontSize: 13, margin: '12px 0 5px' }}>Difficulty</label>
            <select className="form-control" value={level} onChange={(event) => { setLevel(event.target.value); setSaved(false); }}>
              {['Beginner', 'Intermediate', 'Advanced'].map((value) => <option key={value}>{value}</option>)}
            </select>
          </div>
        </aside>
      </div>

      <section className="card" style={{ padding: 22 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <h3 style={{ display: 'flex', alignItems: 'center', gap: 8, margin: 0 }}><Terminal size={20} /> Coding workspace</h3>
          <span className="badge badge-peach">{language} · {level}</span>
        </div>
        <p style={{ color: 'var(--text-muted)', fontSize: 13 }}>Draft your solution below. Drafts are saved in this browser. Secure code execution and hidden test-case grading require a separate sandbox integration.</p>
        <textarea aria-label="Code editor" spellCheck="false" value={code} onChange={(event) => { setCode(event.target.value); setSaved(false); }}
          style={{ width: '100%', minHeight: 230, resize: 'vertical', fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace', fontSize: 14, lineHeight: 1.7, background: '#111827', color: '#e5e7eb', border: '1px solid #374151', borderRadius: 12, padding: 18 }} />
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center', marginTop: 12 }}>
          <button type="button" className="btn btn-primary" onClick={saveDraft}><Save size={16} /> Save draft</button>
          <button type="button" className="btn btn-outline" onClick={() => { setCode(''); setSaved(false); }}><RotateCcw size={16} /> Clear editor</button>
          {saved && <span role="status" style={{ color: 'var(--success)', fontSize: 13 }}><CheckCircle2 size={15} style={{ verticalAlign: 'middle' }} /> Draft saved in this browser</span>}
        </div>
        <p style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 0 }}>Code execution is intentionally disabled until an isolated runner with CPU, memory and time limits is configured.</p>
      </section>
    </div>
  );
}

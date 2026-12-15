import React from 'react';
import { Link } from 'react-router-dom';
import { ClipboardList, Code2, MessageSquareText, ArrowRight, Sparkles, Trophy } from 'lucide-react';

const experiences=[
 {to:'/candidate/technical-assessments',title:'Technical Quiz',tag:'Test your knowledge',description:'Practice MCQs, predict code output, debug snippets and strengthen programming logic.',Icon:ClipboardList,features:['MCQ & output prediction','Debugging & logic questions','Scores and explanations']},
 {to:'/candidate/coding-playground',title:'Coding Playground',tag:'Build hands-on skills',description:'Complete code, solve logic challenges and work on coding problems in a dedicated workspace.',Icon:Code2,features:['Fill in the code','Coding and SQL workspace','Save practice drafts']},
 {to:'/candidate/interview-practice',title:'Interview Practice',tag:'Prepare with AI',description:'Practice role-specific technical interviews and receive structured feedback on your answers.',Icon:MessageSquareText,features:['AI-generated questions','Written answer practice','Strengths and improvements']}
];
export default function LearningLab(){
 return <div style={{display:'grid',gap:22}}>
  <header className="page-header"><div><h2 className="page-title" style={{display:'flex',alignItems:'center',gap:10}}><Sparkles size={27}/> SkillSphere Practice Lab</h2><p className="page-subtitle">One place to prepare for technical tests, improve coding skills and get interview-ready.</p></div></header>
  <div className="card" style={{padding:22,display:'flex',alignItems:'center',gap:16,background:'var(--background-lavender-light)'}}><Trophy size={30}/><div><strong>Your learning journey, your pace</strong><p style={{margin:'5px 0 0',color:'var(--text-secondary)',fontSize:14}}>Choose an experience below. Practice activities are separate from official recruiter assessments.</p></div></div>
  <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(260px,1fr))',gap:18}}>
   {experiences.map(({to,title,tag,description,Icon,features})=><article key={to} className="card" style={{padding:24,display:'flex',flexDirection:'column',gap:14}}>
    <div style={{width:48,height:48,borderRadius:14,display:'grid',placeItems:'center',background:'var(--background-lavender-light)',color:'var(--text-primary)'}}><Icon size={24}/></div>
    <div><span className="badge badge-peach">{tag}</span><h3 style={{fontSize:21,margin:'12px 0 7px'}}>{title}</h3><p style={{fontSize:14,color:'var(--text-secondary)',lineHeight:1.6,margin:0}}>{description}</p></div>
    <ul style={{paddingLeft:19,margin:'0 0 4px',fontSize:13,color:'var(--text-muted)',lineHeight:1.9}}>{features.map(x=><li key={x}>{x}</li>)}</ul>
    <Link to={to} className="btn btn-primary" style={{display:'flex',alignItems:'center',justifyContent:'center',gap:8,marginTop:'auto',textDecoration:'none'}}>Open {title}<ArrowRight size={16}/></Link>
   </article>)}
  </div>
 </div>;
}

import React, { useEffectEvent, useState, useEffect } from 'react';
import {
  Briefcase,
  MapPin,
  DollarSign,
  Clock,
  Sparkles,
  Check,
  ArrowRight,
  Plus,
  Trash2,
  XCircle,
  ClipboardList
} from 'lucide-react';
import {
  fetchJobs,
  applyJob,
  fetchJobApplicationsApi,
  createJobApi,
  deleteJobApi,
  updateJobApplicationStatusApi
} from '../api';
import { JobItem, JobApplicationItem, UserProfile } from '../types';
import confetti from 'canvas-confetti';

interface EmploymentViewProps {
  currentUser: UserProfile;
}

export const EmploymentView: React.FC<EmploymentViewProps> = ({ currentUser }) => {
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [applications, setApplications] = useState<JobApplicationItem[]>([]);
  const [applyingId, setApplyingId] = useState<number | null>(null);
  const [statusMsg, setStatusMsg] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [showCreateModal, setShowCreateModal] = useState(false);

  const [newTitle, setNewTitle] = useState('');
  const [newCompany, setNewCompany] = useState('');
  const [newLocation, setNewLocation] = useState('New Delhi (Hybrid)');
  const [newType, setNewType] = useState('Full-time');
  const [newSalary, setNewSalary] = useState('₹7.0 - 10.0 LPA');
  const [newSkills, setNewSkills] = useState('Python, FastAPI, OpenCV');
  const [newDeadline, setNewDeadline] = useState('2027-12-31');
  const [newDesc, setNewDesc] = useState('');

  const isStaffOrEmployer =
    currentUser.role === 'employer' ||
    currentUser.role === 'admin' ||
    currentUser.role === 'ncct_admin';

  const onLoadData = useEffectEvent(() => loadData());

  useEffect(() => {
    onLoadData();
  }, [currentUser.id, currentUser.role]);

  async function loadData() {
    try {
      const [jobsRes, appsRes] = await Promise.all([
        fetchJobs(currentUser.id),
        fetchJobApplicationsApi()
      ]);
      if (Array.isArray(jobsRes)) setJobs(jobsRes);
      if (Array.isArray(appsRes)) setApplications(appsRes);
    } catch (e) {
      console.error('Employment load error:', e);
    }
  };

  const handleApply = async (job: JobItem) => {
    setApplyingId(job.id);
    setStatusMsg(null);
    try {
      const res = await applyJob(job.id, currentUser.id);
      if (res && res.success) {
        setStatusMsg({ type: 'success', text: res.message || `Applied to ${job.title}` });
        confetti({ particleCount: 50, spread: 60, origin: { y: 0.6 } });
        await loadData();
      } else {
        setStatusMsg({ type: 'error', text: res?.detail || res?.message || 'Unable to submit application.' });
      }
    } catch (e: any) {
      setStatusMsg({ type: 'error', text: e.message || 'Network error while applying.' });
    } finally {
      setApplyingId(null);
    }
  };

  const handleWithdraw = async (appId: number) => {
    setStatusMsg(null);
    const res = await updateJobApplicationStatusApi(appId, 'Withdrawn', 'Withdrawn by student');
    if (res && res.success) {
      setStatusMsg({ type: 'success', text: 'Application withdrawn.' });
      await loadData();
    } else {
      setStatusMsg({ type: 'error', text: res?.detail || 'Failed to withdraw application.' });
    }
  };

  const handleStatusChange = async (appId: number, status: string) => {
    setStatusMsg(null);
    const res = await updateJobApplicationStatusApi(appId, status);
    if (res && res.success) {
      setStatusMsg({ type: 'success', text: `Application #${appId} updated to ${status}.` });
      await loadData();
    } else {
      setStatusMsg({ type: 'error', text: res?.detail || 'Failed to update status.' });
    }
  };

  const handleCreateJob = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim() || !newCompany.trim()) return;
    const res = await createJobApi({
      title: newTitle.trim(),
      company: newCompany.trim(),
      location: newLocation.trim(),
      type: newType,
      salary: newSalary.trim(),
      required_skills: newSkills.trim(),
      deadline: newDeadline,
      description: newDesc.trim() || `${newTitle} opening at ${newCompany}`
    });
    if (res && res.success) {
      setShowCreateModal(false);
      setNewTitle('');
      setNewCompany('');
      setNewDesc('');
      setStatusMsg({ type: 'success', text: res.message || 'Job posted successfully.' });
      await loadData();
    } else {
      setStatusMsg({ type: 'error', text: res?.detail || 'Failed to create job.' });
    }
  };

  const handleDeleteJob = async (jobId: number) => {
    const res = await deleteJobApi(jobId);
    if (res && res.success) {
      setStatusMsg({ type: 'success', text: 'Job listing removed.' });
      await loadData();
    } else {
      setStatusMsg({ type: 'error', text: res?.detail || 'Could not remove job listing.' });
    }
  };

  const getStatusBadgeClass = (status: string) => {
    if (status === 'Hired' || status === 'Shortlisted') return 'badge-emerald';
    if (status === 'Interviewed') return 'badge-cyan';
    if (status === 'Rejected' || status === 'Withdrawn') return 'badge-rose';
    return 'badge-indigo';
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {/* Top Banner */}
      <div className="glass-panel" style={{
        padding: '24px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: '16px',
        borderLeft: '4px solid #06b6d4'
      }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <h2 style={{ fontSize: '1.6rem', color: '#f8fafc' }}>
              Cooperative Employment & AI Placement Portal
            </h2>
            <span className="badge badge-cyan">
              <Sparkles size={12} /> Verified Skill Matching
            </span>
          </div>
          <p style={{ color: 'var(--text-secondary)', marginTop: '4px', maxWidth: '750px' }}>
            Persistent placement tracking between trained cooperative students, verified employers, and administrators.
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
          {isStaffOrEmployer && (
            <button onClick={() => setShowCreateModal(true)} className="gradient-btn" style={{ padding: '10px 16px', fontSize: '0.85rem' }}>
              <Plus size={15} /> Post New Job
            </button>
          )}
          <div style={{ background: 'rgba(255, 255, 255, 0.05)', padding: '10px 16px', borderRadius: '12px', border: '1px solid rgba(255, 255, 255, 0.08)' }}>
            <span style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>Active Profile ({currentUser.role}):</span>
            <p style={{ fontWeight: 700, color: '#f8fafc', fontSize: '0.92rem', margin: 0 }}>{currentUser.name}</p>
          </div>
        </div>
      </div>

      {statusMsg && (
        <div style={{
          padding: '12px 16px',
          borderRadius: '10px',
          background: statusMsg.type === 'success' ? 'rgba(16, 185, 129, 0.12)' : 'rgba(239, 68, 68, 0.12)',
          border: `1px solid ${statusMsg.type === 'success' ? 'rgba(16, 185, 129, 0.3)' : 'rgba(239, 68, 68, 0.3)'}`,
          color: statusMsg.type === 'success' ? '#6ee7b7' : '#fca5a5',
          fontSize: '0.86rem'
        }}>
          {statusMsg.text}
        </div>
      )}

      {/* Jobs Grid */}
      {jobs.length === 0 ? (
        <div className="glass-panel" style={{ padding: '40px', textAlign: 'center', color: 'var(--text-muted)' }}>
          No open job postings available in the database right now.
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: '24px' }}>
          {jobs.map((job) => {
            const existingApp = applications.find(a => a.job_id === job.id && a.user_id === currentUser.id);
            const activeApp = existingApp && existingApp.status !== 'Withdrawn' ? existingApp : null;
            const score = job.skill_match_score ?? 0;

            return (
              <div
                key={job.id}
                className="glass-card-interactive"
                style={{ padding: '24px', display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: '16px' }}
              >
                <div>
                  <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: '10px', marginBottom: '12px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                      <img src={job.logo} alt={job.company} style={{ width: '44px', height: '44px', borderRadius: '10px', objectFit: 'cover', border: '1px solid rgba(255,255,255,0.1)' }} />
                      <div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                          <h4 style={{ fontSize: '1.1rem', color: '#f8fafc', lineHeight: 1.2, margin: 0 }}>{job.title}</h4>
                          {job.is_demo && (
                            <span className="badge badge-gold" style={{ fontSize: '0.62rem', padding: '2px 6px' }}>Sample / Demo</span>
                          )}
                        </div>
                        <p style={{ fontSize: '0.84rem', color: 'var(--text-secondary)', margin: '3px 0 0 0' }}>{job.company}</p>
                      </div>
                    </div>

                    <div style={{
                      textAlign: 'center',
                      background: score >= 75 ? 'rgba(16, 185, 129, 0.15)' : 'rgba(99, 102, 241, 0.15)',
                      border: score >= 75 ? '1px solid rgba(16, 185, 129, 0.3)' : '1px solid rgba(99, 102, 241, 0.3)',
                      padding: '6px 10px',
                      borderRadius: '10px'
                    }}>
                      <span style={{ fontSize: '1.05rem', fontWeight: 800, color: score >= 75 ? '#10b981' : '#818cf8', display: 'block' }}>{score}%</span>
                      <span style={{ fontSize: '0.62rem', color: 'var(--text-muted)', textTransform: 'uppercase' }}>Skill Overlap</span>
                    </div>
                  </div>

                  <p style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginBottom: '14px' }}>{job.description}</p>

                  <div style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(2, 1fr)',
                    gap: '8px',
                    fontSize: '0.78rem',
                    color: 'var(--text-muted)',
                    marginBottom: '14px',
                    background: 'rgba(0, 0, 0, 0.2)',
                    padding: '10px',
                    borderRadius: '10px'
                  }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}><MapPin size={12} color="#06b6d4" /> {job.location}</div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}><DollarSign size={12} color="#10b981" /> {job.salary}</div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}><Briefcase size={12} color="#a855f7" /> {job.type} ({job.status || 'Open'})</div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}><Clock size={12} color="#f59e0b" /> Deadline: {job.deadline}</div>
                  </div>

                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
                    {(job.required_skills || '').split(',').map((skill, i) => (
                      <span key={i} style={{ background: 'rgba(255, 255, 255, 0.05)', color: '#e2e8f0', padding: '3px 8px', borderRadius: '6px', fontSize: '0.7rem' }}>
                        {skill.trim()}
                      </span>
                    ))}
                  </div>
                </div>

                {/* Actions */}
                <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
                  {currentUser.role === 'student' || !isStaffOrEmployer ? (
                    activeApp ? (
                      <>
                        <div className={`badge ${getStatusBadgeClass(activeApp.status)}`} style={{ flex: 1, justifyContent: 'center', padding: '10px', fontSize: '0.85rem' }}>
                          <Check size={15} /> Status: {activeApp.status}
                        </div>
                        {activeApp.status !== 'Hired' && activeApp.status !== 'Rejected' && (
                          <button
                            type="button"
                            onClick={() => handleWithdraw(activeApp.id)}
                            style={{ padding: '10px 12px', borderRadius: '8px', border: '1px solid rgba(239,68,68,0.3)', background: 'rgba(239,68,68,0.1)', color: '#fca5a5', cursor: 'pointer', fontSize: '0.8rem', display: 'flex', alignItems: 'center', gap: '4px' }}
                          >
                            <XCircle size={14} /> Withdraw
                          </button>
                        )}
                      </>
                    ) : (
                      <button
                        onClick={() => handleApply(job)}
                        disabled={applyingId === job.id || job.status === 'Closed'}
                        className="gradient-btn"
                        style={{ width: '100%', padding: '12px', fontSize: '0.9rem' }}
                      >
                        {job.status === 'Closed' ? 'Closed' : applyingId === job.id ? 'Submitting...' : <><span>Apply with ERP Profile</span><ArrowRight size={16} /></>}
                      </button>
                    )
                  ) : (
                    <button
                      type="button"
                      onClick={() => handleDeleteJob(job.id)}
                      style={{ width: '100%', padding: '10px', borderRadius: '8px', border: '1px solid rgba(239,68,68,0.3)', background: 'rgba(239,68,68,0.08)', color: '#fca5a5', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '6px', fontSize: '0.84rem' }}
                    >
                      <Trash2 size={14} /> Remove Listing
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Applications Pipeline Section */}
      <div className="glass-panel" style={{ padding: '24px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px' }}>
          <ClipboardList size={18} color="#38bdf8" />
          <h3 style={{ fontSize: '1.15rem', margin: 0 }}>
            {isStaffOrEmployer ? 'Candidate Applications Review Queue' : 'My Submitted Job Applications'}
          </h3>
        </div>
        {applications.length === 0 ? (
          <div style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>No applications recorded yet.</div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            {applications.map(app => (
              <div key={app.id} style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.07)', borderRadius: '10px', padding: '14px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '12px' }}>
                <div>
                  <div style={{ fontWeight: 700, color: '#f8fafc', fontSize: '0.94rem' }}>
                    {app.job_title} <span style={{ color: 'var(--text-muted)', fontWeight: 400 }}>— {app.company}</span>
                  </div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginTop: '3px' }}>
                    Applicant: <strong>{app.applicant_name}</strong> • Match: <strong>{app.match_score}%</strong> • Applied: {app.applied_at ? app.applied_at.slice(0, 10) : 'N/A'}
                  </div>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                  <span className={`badge ${getStatusBadgeClass(app.status)}`}>{app.status}</span>
                  {isStaffOrEmployer && app.status !== 'Withdrawn' && (
                    <select
                      value={app.status}
                      onChange={(e) => handleStatusChange(app.id, e.target.value)}
                      style={{ background: '#0f172a', color: '#f8fafc', border: '1px solid rgba(255,255,255,0.15)', borderRadius: '6px', padding: '5px 8px', fontSize: '0.78rem' }}
                    >
                      {['Applied', 'Shortlisted', 'Interviewed', 'Hired', 'Rejected'].map(st => (
                        <option key={st} value={st}>{st}</option>
                      ))}
                    </select>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Create Job Modal for Employers / Admins */}
      {showCreateModal && (
        <div style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.75)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 120, padding: '16px' }}>
          <form onSubmit={handleCreateJob} className="glass-panel" style={{ maxWidth: '480px', width: '100%', padding: '24px', background: '#0f172a', display: 'flex', flexDirection: 'column', gap: '12px' }}>
            <h3 style={{ margin: 0, color: '#f8fafc' }}>Post New Job Opening</h3>
            <input required placeholder="Job Title" value={newTitle} onChange={e => setNewTitle(e.target.value)} style={{ padding: '10px', borderRadius: '8px', background: 'rgba(255,255,255,0.05)', color: '#f8fafc', border: '1px solid rgba(255,255,255,0.12)' }} />
            <input required placeholder="Organization / Company" value={newCompany} onChange={e => setNewCompany(e.target.value)} style={{ padding: '10px', borderRadius: '8px', background: 'rgba(255,255,255,0.05)', color: '#f8fafc', border: '1px solid rgba(255,255,255,0.12)' }} />
            <input placeholder="Location" value={newLocation} onChange={e => setNewLocation(e.target.value)} style={{ padding: '10px', borderRadius: '8px', background: 'rgba(255,255,255,0.05)', color: '#f8fafc', border: '1px solid rgba(255,255,255,0.12)' }} />
            <div style={{ display: 'flex', gap: '8px' }}>
              <select value={newType} onChange={e => setNewType(e.target.value)} style={{ flex: 1, padding: '10px', borderRadius: '8px', background: '#0f172a', color: '#f8fafc', border: '1px solid rgba(255,255,255,0.12)' }}>
                <option value="Full-time">Full-time</option>
                <option value="Internship">Internship</option>
                <option value="Cooperative Apprentice">Cooperative Apprentice</option>
              </select>
              <input placeholder="Salary" value={newSalary} onChange={e => setNewSalary(e.target.value)} style={{ flex: 1, padding: '10px', borderRadius: '8px', background: 'rgba(255,255,255,0.05)', color: '#f8fafc', border: '1px solid rgba(255,255,255,0.12)' }} />
            </div>
            <input required placeholder="Required Skills (comma separated)" value={newSkills} onChange={e => setNewSkills(e.target.value)} style={{ padding: '10px', borderRadius: '8px', background: 'rgba(255,255,255,0.05)', color: '#f8fafc', border: '1px solid rgba(255,255,255,0.12)' }} />
            <input type="date" value={newDeadline} onChange={e => setNewDeadline(e.target.value)} style={{ padding: '10px', borderRadius: '8px', background: 'rgba(255,255,255,0.05)', color: '#f8fafc', border: '1px solid rgba(255,255,255,0.12)' }} />
            <textarea rows={3} placeholder="Role Description" value={newDesc} onChange={e => setNewDesc(e.target.value)} style={{ padding: '10px', borderRadius: '8px', background: 'rgba(255,255,255,0.05)', color: '#f8fafc', border: '1px solid rgba(255,255,255,0.12)' }} />
            <div style={{ display: 'flex', gap: '10px', justifyContent: 'flex-end', marginTop: '6px' }}>
              <button type="button" onClick={() => setShowCreateModal(false)} style={{ padding: '9px 16px', borderRadius: '8px', border: '1px solid rgba(255,255,255,0.15)', background: 'transparent', color: '#f8fafc', cursor: 'pointer' }}>Cancel</button>
              <button type="submit" className="gradient-btn" style={{ padding: '9px 18px' }}>Publish Job</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};

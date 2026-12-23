import React, { useEffectEvent, useEffect, useState } from 'react';
import {
  Users,
  CalendarCheck,
  GraduationCap,
  Briefcase,
  TrendingUp,
  ShieldAlert,
  Download,
  PieChart as PieIcon,
  BarChart2,
  Sparkles,
  CheckCircle2,
  AlertTriangle,
  Award,
  BookOpen,
  Code2,
  Target,
  Layers
} from 'lucide-react';
import { fetchAnalytics, fetchMyAnalyticsApi, fetchAttendanceLogs } from '../api';
import { AnalyticsData, StudentAnalyticsData, UserProfile } from '../types';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend,
  ArcElement,
  PointElement,
  LineElement
} from 'chart.js';
import { Bar, Doughnut } from 'react-chartjs-2';

ChartJS.register(
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend,
  ArcElement,
  PointElement,
  LineElement
);

interface AnalyticsViewProps {
  currentUser?: UserProfile;
  setActiveTab?: (tab: string) => void;
}

export const AnalyticsView: React.FC<AnalyticsViewProps> = ({ currentUser, setActiveTab }) => {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [studentData, setStudentData] = useState<StudentAnalyticsData | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const isStudent = currentUser?.role === 'student';

  async function loadAnalytics(showLoading = false) {
    try {
      if (isStudent) {
        const res = await fetchMyAnalyticsApi();
        if (typeof res?.attendance_percentage !== 'number') throw new Error('Missing student analytics');
        setStudentData(res);
      } else {
        const res = await fetchAnalytics();
        if (!res?.metrics) throw new Error('Missing analytics metrics');
        setData(res);
      }
      setErrorMsg(null);
    } catch {
      setErrorMsg('Unable to load analytics from backend database.');
    } finally {
      if (showLoading) setIsLoading(false);
    }
  };

  const onLoadAnalytics = useEffectEvent((showLoading: boolean) => loadAnalytics(showLoading));

  useEffect(() => {
    const initial = window.setTimeout(() => onLoadAnalytics(true), 0);
    const interval = setInterval(() => {
      onLoadAnalytics(false);
    }, 10000);
    return () => {
      window.clearTimeout(initial);
      clearInterval(interval);
    };
  }, [currentUser?.student_id, isStudent]);

  const handleExportCSV = async () => {
    try {
      const logs = await fetchAttendanceLogs();
      const rows = Array.isArray(logs) ? logs : [];
      const header = 'ID,Student ID,Student Name,Date,Time,Method,Status,Geofence Status\n';
      const body = rows
        .map((r: any) =>
          [
            r.id,
            `"${(r.student_id || '').replace(/"/g, '""')}"`,
            `"${(r.student_name || '').replace(/"/g, '""')}"`,
            r.date || '',
            r.time || '',
            `"${(r.method || '').replace(/"/g, '""')}"`,
            `"${(r.status || '').replace(/"/g, '""')}"`,
            `"${(r.geofence_status || '').replace(/"/g, '""')}"`
          ].join(',')
        )
        .join('\n');
      const blob = new Blob([header + body], { type: 'text/csv;charset=utf-8;' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.setAttribute('href', url);
      link.setAttribute('download', `CoopSync_Attendance_Report_${new Date().toISOString().slice(0, 10)}.csv`);
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
    } catch (err) {
      console.error('CSV export error:', err);
    }
  };

  const chartOptions: any = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        position: 'top',
        labels: { color: '#94a3b8', font: { family: 'Plus Jakarta Sans', size: 12 } }
      },
      tooltip: {
        backgroundColor: '#0f172a',
        titleColor: '#f8fafc',
        bodyColor: '#94a3b8',
        padding: 10,
        borderColor: 'rgba(255,255,255,0.1)',
        borderWidth: 1
      }
    },
    scales: {
      x: {
        grid: { color: 'rgba(255, 255, 255, 0.05)' },
        ticks: { color: '#94a3b8' }
      },
      y: {
        beginAtZero: true,
        grid: { color: 'rgba(255, 255, 255, 0.05)' },
        ticks: { color: '#94a3b8' }
      }
    }
  };

  if (errorMsg && !(isStudent ? studentData : data)) {
    return <div role="alert" className="glass-panel" style={{ padding: 24 }}>{errorMsg}</div>;
  }

  if (isLoading) {
    return (
      <div className="glass-panel" style={{ padding: '40px', textAlign: 'center', color: 'var(--text-secondary)' }}>
        Loading real-time database analytics...
      </div>
    );
  }

  // ==============================================================
  // STUDENT PORTAL DASHBOARD (100% REAL DATABASE METRICS)
  // ==============================================================
  if (isStudent) {
    const attendancePct = studentData?.attendance_percentage ?? 0;
    const totalSessions = studentData?.total_sessions ?? 0;
    const attendanceCount = studentData?.attendance_count ?? 0;
    const isEligibleForExams = totalSessions > 0 && attendancePct >= 75.0;

    const weeklyLabels = studentData?.weekly_attendance?.map(w => w.label) || [];
    const studentWeeklyAttendanceData = {
      labels: weeklyLabels,
      datasets: [
        {
          label: 'Attended',
          data: studentData?.weekly_attendance?.map(w => w.present) || [],
          backgroundColor: '#10b981',
          borderRadius: 6,
        },
        {
          label: 'Absent',
          data: studentData?.weekly_attendance?.map(w => w.absent) || [],
          backgroundColor: 'rgba(239, 68, 68, 0.55)',
          borderRadius: 6,
        },
      ],
    };

    const courseList = studentData?.course_progress_list || [];
    const studentCourseProgressDoughnut = {
      labels: courseList.map(c => `${c.course_title} (${c.progress_percentage}%)`),
      datasets: [
        {
          data: courseList.map(c => c.progress_percentage),
          backgroundColor: ['#6366f1', '#06b6d4', '#10b981', '#f59e0b', '#ec4899'],
          borderWidth: 0,
        },
      ],
    };

    const verifiedSkills = studentData?.verified_skills || [];
    const jobMatches = studentData?.job_matches || [];
    const topMatch = jobMatches[0];

    const studentPlacementReadinessData = {
      labels: jobMatches.map(j => j.title),
      datasets: [
        {
          label: 'Skill Match %',
          data: jobMatches.map(j => j.match_score),
          backgroundColor: ['#10b981', '#06b6d4', '#6366f1', '#f59e0b', '#8b5cf6'].slice(0, jobMatches.length),
          borderRadius: 6,
        }
      ]
    };

    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
        {errorMsg && (
          <div className="glass-panel" style={{ padding: '12px 16px', color: '#fca5a5', borderColor: 'rgba(239,68,68,0.3)' }}>
            {errorMsg}
          </div>
        )}

        {/* Welcome & Eligibility Banner */}
        <div className="glass-panel" style={{
          padding: '26px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '16px',
          borderLeft: isEligibleForExams ? '4px solid #10b981' : '4px solid #f59e0b'
        }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <h2 style={{ fontSize: '1.65rem', color: '#f8fafc' }}>
                Academic Performance & Attendance Dashboard
              </h2>
              <span className="badge badge-cyan">
                <GraduationCap size={13} /> {currentUser?.semester || 'Sem 5'} • {currentUser?.department || 'CSE'}
              </span>
            </div>
            <p style={{ color: 'var(--text-secondary)', marginTop: '4px', maxWidth: '750px' }}>
              Logged in as: <strong style={{ color: '#f8fafc' }}>{currentUser?.name}</strong> (ID: {currentUser?.student_id || currentUser?.id}).
              All metrics below are computed directly from database records.
            </p>
          </div>

          <div style={{
            display: 'flex',
            alignItems: 'center',
            gap: '10px',
            background: isEligibleForExams ? 'rgba(16, 185, 129, 0.12)' : 'rgba(245, 158, 11, 0.12)',
            padding: '12px 18px',
            borderRadius: '12px',
            border: isEligibleForExams ? '1px solid rgba(16, 185, 129, 0.3)' : '1px solid rgba(245, 158, 11, 0.3)'
          }}>
            {isEligibleForExams ? <CheckCircle2 size={24} color="#10b981" /> : <AlertTriangle size={24} color="#f59e0b" />}
            <div>
              <div style={{ fontSize: '0.92rem', fontWeight: 700, color: isEligibleForExams ? '#34d399' : '#fbbf24' }}>
                {totalSessions === 0
                  ? 'No Sessions Recorded Yet'
                  : isEligibleForExams
                  ? 'Examination Eligible'
                  : 'Below 75% Threshold'}
              </div>
              <div style={{ fontSize: '0.74rem', color: 'var(--text-muted)' }}>
                {totalSessions === 0
                  ? 'Attendance will appear once sessions are logged'
                  : `${attendancePct}% (${attendanceCount}/${totalSessions} sessions)`}
              </div>
            </div>
          </div>
        </div>

        {/* 4 Real Student KPI Cards */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '20px' }}>
          <div className="glass-card-interactive stat-card">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', fontWeight: 600 }}>Overall Attendance</span>
              <CalendarCheck size={18} color="#34d399" />
            </div>
            <div style={{ marginTop: '16px' }}>
              <h3 style={{ fontSize: '2rem', fontWeight: 800, color: '#f8fafc' }}>{attendancePct}%</h3>
              <span style={{ fontSize: '0.75rem', color: '#10b981', display: 'flex', alignItems: 'center', gap: '4px', marginTop: '4px' }}>
                <CheckCircle2 size={12} /> {attendanceCount} / {totalSessions} Campus Sessions
              </span>
            </div>
          </div>

          <div className="glass-card-interactive stat-card">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', fontWeight: 600 }}>LMS Course Progress</span>
              <BookOpen size={18} color="#818cf8" />
            </div>
            <div style={{ marginTop: '16px' }}>
              <h3 style={{ fontSize: '2rem', fontWeight: 800, color: '#f8fafc' }}>
                {studentData?.avg_course_progress ?? 0}%
              </h3>
              <span style={{ fontSize: '0.75rem', color: '#38bdf8', display: 'flex', alignItems: 'center', gap: '4px', marginTop: '4px' }}>
                <Layers size={12} /> {studentData?.completed_courses_count ?? 0} / {studentData?.enrolled_courses_count ?? 0} Enrolled Courses Completed
              </span>
            </div>
          </div>

          <div className="glass-card-interactive stat-card">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', fontWeight: 600 }}>Verified Credentials</span>
              <Award size={18} color="#fbbf24" />
            </div>
            <div style={{ marginTop: '16px' }}>
              <h3 style={{ fontSize: '2rem', fontWeight: 800, color: '#f8fafc' }}>
                {studentData?.certificates_count ?? 0} Issued
              </h3>
              <span style={{ fontSize: '0.75rem', color: '#fbbf24', display: 'flex', alignItems: 'center', gap: '4px', marginTop: '4px' }}>
                <Sparkles size={12} /> Avg Assessment: {studentData?.avg_assessment_score ?? 0}%
              </span>
            </div>
          </div>

          <div className="glass-card-interactive stat-card">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', fontWeight: 600 }}>Top Job Match</span>
              <Target size={18} color="#22d3ee" />
            </div>
            <div style={{ marginTop: '16px' }}>
              <h3 style={{ fontSize: '2rem', fontWeight: 800, color: '#38bdf8' }}>
                {topMatch ? `${topMatch.match_score}% Match` : 'No Jobs'}
              </h3>
              <span style={{ fontSize: '0.75rem', color: '#10b981', display: 'flex', alignItems: 'center', gap: '4px', marginTop: '4px' }}>
                <Briefcase size={12} /> {topMatch ? topMatch.title : `${studentData?.applications_count ?? 0} Applications`}
              </span>
            </div>
          </div>
        </div>

        {/* Graphs Row 1 */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(420px, 1fr))', gap: '24px' }}>
          <div className="glass-panel" style={{ padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <BarChart2 size={18} color="#10b981" />
              <h3 style={{ fontSize: '1.1rem' }}>Session Attendance History</h3>
            </div>
            <div style={{ height: '260px', width: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              {weeklyLabels.length > 0 ? (
                <Bar data={studentWeeklyAttendanceData} options={chartOptions} />
              ) : (
                <span style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>No attendance dates recorded in database yet.</span>
              )}
            </div>
          </div>

          <div className="glass-panel" style={{ padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <PieIcon size={18} color="#06b6d4" />
              <h3 style={{ fontSize: '1.1rem' }}>Enrolled Course Completion (%)</h3>
            </div>
            <div style={{ height: '260px', width: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              {courseList.length > 0 ? (
                <Doughnut
                  data={studentCourseProgressDoughnut}
                  options={{ responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'right', labels: { color: '#94a3b8', font: { size: 11 } } } } }}
                />
              ) : (
                <span style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>Not enrolled in any LMS courses yet.</span>
              )}
            </div>
          </div>
        </div>

        {/* Graphs Row 2 */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(420px, 1fr))', gap: '24px' }}>
          <div className="glass-panel" style={{ padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <Code2 size={18} color="#6366f1" />
                <h3 style={{ fontSize: '1.1rem' }}>Verified Skills & Evidence</h3>
              </div>
              <span className="badge badge-indigo" style={{ fontSize: '0.7rem' }}>
                {verifiedSkills.length} Verified
              </span>
            </div>
            {verifiedSkills.length > 0 ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                {verifiedSkills.map((sk, idx) => (
                  <div key={idx} style={{ background: 'rgba(255,255,255,0.03)', padding: '10px 14px', borderRadius: '8px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <div>
                      <strong style={{ color: '#f8fafc', fontSize: '0.88rem' }}>{sk.skill_name}</strong>
                      <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                        {sk.source} {sk.evidence_ref ? `• ${sk.evidence_ref}` : ''}
                      </div>
                    </div>
                    <span className="badge badge-emerald" style={{ fontSize: '0.7rem' }}>{sk.level}</span>
                  </div>
                ))}
              </div>
            ) : (
              <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem', padding: '20px 0' }}>
                No course-verified skills recorded yet. Complete a course (100%) to earn verified skills.
                {studentData?.profile_skills && studentData.profile_skills.length > 0 && (
                  <div style={{ marginTop: '10px' }}>
                    <span style={{ color: 'var(--text-secondary)' }}>Self-listed profile skills: </span>
                    {studentData.profile_skills.join(', ')}
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="glass-panel" style={{ padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Target size={18} color="#f59e0b" />
              <h3 style={{ fontSize: '1.1rem' }}>Job Skill Overlap (Database Listings)</h3>
            </div>
            <div style={{ height: '260px', width: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              {jobMatches.length > 0 ? (
                <Bar
                  data={studentPlacementReadinessData}
                  options={{
                    ...chartOptions,
                    scales: {
                      x: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8', font: { size: 10 } } },
                      y: { min: 0, max: 100, grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } }
                    }
                  }}
                />
              ) : (
                <span style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>No open job postings available in database.</span>
              )}
            </div>
          </div>
        </div>
      </div>
    );
  }

  // ==============================================================
  // ADMIN / TRAINER ANALYTICS DASHBOARD (100% REAL DATABASE METRICS)
  // ==============================================================
  const metrics = data?.metrics;
  const adminBarChartData = {
    labels: data?.daily_attendance_trend?.map(d => d.day) || [],
    datasets: [
      {
        label: 'Present Students',
        data: data?.daily_attendance_trend?.map(d => d.present) || [],
        backgroundColor: '#6366f1',
        borderRadius: 6,
      },
      {
        label: 'Absent / Not Recorded',
        data: data?.daily_attendance_trend?.map(d => d.absent) || [],
        backgroundColor: 'rgba(239, 68, 68, 0.45)',
        borderRadius: 6,
      },
    ],
  };

  const deptList = data?.department_distribution || [];
  const adminDoughnutData = {
    labels: deptList.map(d => d.department),
    datasets: [
      {
        data: deptList.map(d => d.students),
        backgroundColor: deptList.map(d => d.color || '#6366f1'),
        borderWidth: 0,
      },
    ],
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {errorMsg && (
        <div className="glass-panel" style={{ padding: '12px 16px', color: '#fca5a5' }}>
          {errorMsg}
        </div>
      )}

      <div className="glass-panel" style={{
        padding: '24px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: '16px',
        borderLeft: '4px solid #a855f7'
      }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <h2 style={{ fontSize: '1.6rem', color: '#f8fafc' }}>
              Cooperative ERP Intelligence & Analytics
            </h2>
            <span className="badge badge-indigo">
              <TrendingUp size={12} /> Live Database Telemetry
            </span>
          </div>
          <p style={{ color: 'var(--text-secondary)', marginTop: '4px', maxWidth: '750px' }}>
            Real-time institutional KPIs calculated strictly from SQL aggregations across users, enrollments, assessments, attendance, and placements.
          </p>
        </div>

        <button onClick={handleExportCSV} className="gradient-btn" style={{ padding: '10px 18px', fontSize: '0.85rem' }}>
          <Download size={16} /> Export Attendance CSV
        </button>
      </div>

      {/* Primary KPI Grid */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '18px' }}>
        <div className="glass-card-interactive stat-card">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', fontWeight: 600 }}>Total / Active Students</span>
            <Users size={18} color="#818cf8" />
          </div>
          <div style={{ marginTop: '14px' }}>
            <h3 style={{ fontSize: '1.9rem', fontWeight: 800, color: '#f8fafc' }}>
              {metrics?.total_students ?? 0} <span style={{ fontSize: '1rem', color: 'var(--text-muted)' }}>/ {metrics?.active_students ?? 0} active</span>
            </h3>
            <span style={{ fontSize: '0.74rem', color: '#94a3b8' }}>Faculty / Trainers: {metrics?.total_faculty ?? 0}</span>
          </div>
        </div>

        <div className="glass-card-interactive stat-card">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', fontWeight: 600 }}>Overall Attendance</span>
            <CalendarCheck size={18} color="#34d399" />
          </div>
          <div style={{ marginTop: '14px' }}>
            <h3 style={{ fontSize: '1.9rem', fontWeight: 800, color: '#f8fafc' }}>{metrics?.attendance_rate ?? 0}%</h3>
            <span style={{ fontSize: '0.74rem', color: '#38bdf8' }}>
              Present Today: {metrics?.present_today ?? 0} ({metrics?.today_attendance_rate ?? 0}%)
            </span>
          </div>
        </div>

        <div className="glass-card-interactive stat-card">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', fontWeight: 600 }}>Course Completion</span>
            <GraduationCap size={18} color="#fbbf24" />
          </div>
          <div style={{ marginTop: '14px' }}>
            <h3 style={{ fontSize: '1.9rem', fontWeight: 800, color: '#f8fafc' }}>{metrics?.course_completion_rate ?? 0}%</h3>
            <span style={{ fontSize: '0.74rem', color: '#fbbf24' }}>
              {metrics?.completed_enrollments ?? 0} / {metrics?.course_enrollments ?? 0} Enrollments ({metrics?.total_courses ?? 0} Courses)
            </span>
          </div>
        </div>

        <div className="glass-card-interactive stat-card">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', fontWeight: 600 }}>Placements & Certs</span>
            <Briefcase size={18} color="#22d3ee" />
          </div>
          <div style={{ marginTop: '14px' }}>
            <h3 style={{ fontSize: '1.9rem', fontWeight: 800, color: '#f8fafc' }}>{metrics?.placement_rate ?? 0}%</h3>
            <span style={{ fontSize: '0.74rem', color: '#10b981' }}>
              Apps: {metrics?.placement_applications ?? 0} (Hired: {metrics?.successful_placements ?? 0}) • Certs: {metrics?.certificates_issued ?? 0}
            </span>
          </div>
        </div>

        <div className="glass-card-interactive stat-card">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span style={{ fontSize: '0.85rem', color: 'var(--text-secondary)', fontWeight: 600 }}>Academic & Risk Health</span>
            <ShieldAlert size={18} color="#f87171" />
          </div>
          <div style={{ marginTop: '14px' }}>
            <h3 style={{ fontSize: '1.9rem', fontWeight: 800, color: '#f8fafc' }}>{metrics?.avg_assessment_score ?? 0}% Avg</h3>
            <span style={{ fontSize: '0.74rem', color: '#fca5a5' }}>
              At-Risk: {metrics?.at_risk_students ?? 0} • Institutional Index: {metrics?.institutional_performance ?? 0}%
            </span>
          </div>
        </div>
      </div>

      {/* Early Warning Quick Banner */}
      <div className="glass-panel" style={{
        padding: '20px 24px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: '16px',
        background: 'linear-gradient(135deg, rgba(239, 68, 68, 0.08) 0%, rgba(99, 102, 241, 0.08) 100%)',
        border: '1px solid rgba(239, 68, 68, 0.25)'
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
          <ShieldAlert size={28} color="#ef4444" />
          <div>
            <h4 style={{ fontSize: '1.05rem', fontWeight: 700, color: '#f8fafc', margin: 0 }}>
              Early Warning & Risk Prediction ({metrics?.at_risk_students ?? 0} High-Risk Flagged)
            </h4>
            <p style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', margin: '4px 0 0 0' }}>
              Statistical risk scoring computed from attendance, assessments, and LMS enrollments.
            </p>
          </div>
        </div>
        {setActiveTab && (
          <button onClick={() => setActiveTab('early-warning')} className="gradient-btn gradient-btn-danger" style={{ padding: '8px 18px', fontSize: '0.85rem' }}>
            Open Early Warning Dashboard →
          </button>
        )}
      </div>

      {/* Charts 2-Column Section */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(420px, 1fr))', gap: '24px' }}>
        <div className="glass-panel" style={{ padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <BarChart2 size={18} color="#6366f1" />
            <h3 style={{ fontSize: '1.1rem' }}>5-Day Attendance Trend</h3>
          </div>
          <div style={{ height: '260px', width: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            {(data?.daily_attendance_trend?.length ?? 0) > 0 ? (
              <Bar data={adminBarChartData} options={chartOptions} />
            ) : (
              <span style={{ color: 'var(--text-muted)' }}>No attendance trend data yet.</span>
            )}
          </div>
        </div>

        <div className="glass-panel" style={{ padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <PieIcon size={18} color="#10b981" />
            <h3 style={{ fontSize: '1.1rem' }}>Department Enrollment</h3>
          </div>
          <div style={{ height: '260px', width: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
            {deptList.length > 0 ? (
              <Doughnut data={adminDoughnutData} options={{ responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'right', labels: { color: '#94a3b8' } } } }} />
            ) : (
              <span style={{ color: 'var(--text-muted)' }}>No student department records yet.</span>
            )}
          </div>
        </div>
      </div>

      {/* In-Demand Skills from DB Jobs */}
      <div className="glass-panel" style={{ padding: '24px' }}>
        <h3 style={{ fontSize: '1.1rem', marginBottom: '16px' }}>
          Job Market In-Demand Skills (Computed from Database Job Listings)
        </h3>
        {(data?.in_demand_skills?.length ?? 0) > 0 ? (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '16px' }}>
            {data?.in_demand_skills?.map((item, idx) => (
              <div key={idx} style={{ background: 'rgba(255, 255, 255, 0.03)', padding: '14px', borderRadius: '12px', border: '1px solid rgba(255, 255, 255, 0.06)' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '8px', fontSize: '0.85rem' }}>
                  <span style={{ fontWeight: 600 }}>{item.skill}</span>
                  <span style={{ color: '#38bdf8', fontWeight: 700 }}>{item.demand}% ({item.job_count || 1} jobs)</span>
                </div>
                <div style={{ height: '6px', background: 'rgba(255,255,255,0.1)', borderRadius: '3px', overflow: 'hidden' }}>
                  <div style={{ width: `${item.demand}%`, height: '100%', background: 'linear-gradient(90deg, #6366f1, #06b6d4)' }} />
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>No active job postings to aggregate skill demand from.</div>
        )}
      </div>
    </div>
  );
};

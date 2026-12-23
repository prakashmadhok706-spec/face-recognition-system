import React from 'react';
import '@testing-library/jest-dom/vitest';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { ErrorBoundary } from '../components/ErrorBoundary';
import { AnalyticsView } from '../components/AnalyticsView';
import { EmploymentView } from '../components/EmploymentView';
import { setAuthTokens, getAccessToken, clearAuthTokens } from '../api';
import { UserProfile } from '../types';

// jsdom has no canvas renderer. Keep the chart data visible to component tests.
vi.mock('react-chartjs-2', () => {
  const Chart = ({ data }: { data: { labels?: string[] } }) => (
    <div role="img" aria-label={data.labels?.join(', ')} />
  );
  return { Bar: Chart, Doughnut: Chart };
});

const STUDENT_USER: UserProfile = {
  id: 2,
  student_id: 'STU001',
  roll_number: 'R001',
  name: 'Ananya Verma',
  email: 'ananya@coopsync.edu',
  role: 'student',
  department: 'Cooperative Banking',
  semester: 'Sem 5',
  skills: 'Accounting, Tally',
  avatar: '',
};

const EMPLOYER_USER: UserProfile = {
  id: 5,
  student_id: 'EMP001',
  roll_number: '',
  name: 'Cooperative Bank HR',
  email: 'hr@coopbank.edu',
  role: 'employer',
  department: 'Placement',
  semester: 'Staff',
  skills: '',
  avatar: '',
};

describe('Phase 5 Frontend Quality & Integration Tests', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    clearAuthTokens();
  });

  it('manages JWT access token lifecycle in memory', () => {
    expect(getAccessToken()).toBeNull();
    setAuthTokens('abc.jwt.token', 'refresh.jwt.token');
    expect(getAccessToken()).toBe('abc.jwt.token');
    clearAuthTokens();
    expect(getAccessToken()).toBeNull();
  });

  it('ErrorBoundary catches render exceptions and shows retry button', () => {
    const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {});
    const ThrowingChild: React.FC = () => {
      throw new Error('Simulated widget crash');
    };

    render(
      <ErrorBoundary>
        <ThrowingChild />
      </ErrorBoundary>
    );

    expect(screen.getByText('Something went wrong')).toBeInTheDocument();
    expect(screen.getByText('Simulated widget crash')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Retry View/i })).toBeInTheDocument();
    consoleSpy.mockRestore();
  });

  it('AnalyticsView renders real student personal metrics from backend API', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({
        student_id: 'STU001',
        student_name: 'Ananya Verma',
        attendance_count: 4,
        total_sessions: 5,
        attendance_percentage: 80.0,
        weekly_attendance: [{ label: '2026-12-18', present: 1, absent: 0 }],
        enrolled_courses_count: 2,
        completed_courses_count: 1,
        avg_course_progress: 60.0,
        course_progress_list: [],
        avg_assessment_score: 88.5,
        certificates_count: 1,
        certificates: [{ certificate_no: 'CS-101', course_title: 'Audit', grade: 'A+' }],
        verified_skills: [{ skill_name: 'Cooperative Audit', level: 'Verified', source: 'Course', verified: true }],
        profile_skills: ['Accounting'],
        job_matches: [],
        applications_count: 1,
      }),
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<AnalyticsView currentUser={STUDENT_USER} setActiveTab={() => {}} />);

    await waitFor(() => {
      expect(screen.getByText(/80% \(4\/5 sessions\)/)).toBeInTheDocument();
    });
    expect(screen.getByRole('img', { name: '2026-12-18' })).toBeInTheDocument();
    expect(screen.getByText('Cooperative Audit')).toBeInTheDocument();
  });

  it('EmploymentView displays Demo Sample badge for is_demo jobs and Post Job button for employers', async () => {
    const fetchMock = vi.fn(async (url: RequestInfo | URL) => {
      const urlStr = String(url);
      if (urlStr.includes('/api/jobs/applications')) {
        return { ok: true, status: 200, json: async () => [] } as Response;
      }
      return {
        ok: true,
        status: 200,
        json: async () => [
          {
            id: 1,
            title: 'Sample Cooperative Analyst',
            company: 'NCCT Demo Org',
            location: 'Pune',
            type: 'Full-time',
            salary: '5 LPA',
            required_skills: 'Accounting',
            description: 'Demo job',
            openings: 2,
            deadline: '2027-12-31',
            status: 'Open',
            is_demo: true,
            min_attendance_pct: 0,
            logo: '',
            skill_match_score: 100,
          },
        ],
      } as Response;
    });
    vi.stubGlobal('fetch', fetchMock);

    render(<EmploymentView currentUser={EMPLOYER_USER} />);

    await waitFor(() => {
      expect(screen.getByText('Sample Cooperative Analyst')).toBeInTheDocument();
    });
    expect(screen.getByText(/Sample \/ Demo/i)).toBeInTheDocument();
    const postBtn = screen.getByRole('button', { name: /Post New Job/i });
    expect(postBtn).toBeInTheDocument();
    fireEvent.click(postBtn);
    expect(screen.getByText(/Post New Job Opening/i)).toBeInTheDocument();
  });
});

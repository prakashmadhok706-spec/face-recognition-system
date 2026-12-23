import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import type { UserProfile } from '../types';
import { LandingPage } from '../components/LandingPage';
import { CoursesView } from '../components/CoursesView';
import { AnalyticsView } from '../components/AnalyticsView';
import { AttendanceManagerView } from '../components/AttendanceManagerView';
import { EarlyWarningView } from '../components/EarlyWarningView';
import { FaceAttendanceView } from '../components/FaceAttendanceView';
import { QRAttendanceView } from '../components/QRAttendanceView';
import { ProgrammesView } from '../components/ProgrammesView';
import { StudentERPView } from '../components/StudentERPView';
import { CertificatesView } from '../components/CertificatesView';
import { EmploymentView } from '../components/EmploymentView';
import { AIChatModal } from '../components/AIChatModal';

vi.mock('react-chartjs-2', () => ({ Line: () => null, Bar: () => null, Doughnut: () => null }));

const admin: UserProfile = {
  id: 1, name: 'Test Admin', role: 'admin', student_id: 'A1', roll_number: '',
  email: 'admin@example.test', department: 'CS', semester: 'Staff', skills: '', avatar: '',
};

beforeAll(() => {
  HTMLElement.prototype.scrollIntoView = vi.fn();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

it.each(['Admin', 'Student'])('opens the %s sign-in form', portal => {
  render(<LandingPage allUsers={[]} isOnline onLoginSuccess={vi.fn()} />);
  fireEvent.click(screen.getByText('Login as ' + portal));
  expect(screen.getByText('Sign In to ' + portal + ' Portal')).toBeInTheDocument();
});

describe('Courses response handling', () => {
  it.each([
    [401, /sign in again/i], [403, /permission/i], [500, /could not load/i], [200, /invalid course list/i],
  ] as const)('recovers after an error object with HTTP %s', async (status, message) => {
    let retry = false;
    vi.stubGlobal('fetch', async (url: string) => {
      if (!url.endsWith('/courses')) return Response.json([]);
      return retry
        ? Response.json([{ id: 7, title: 'Applied Computing', description: null, category: null }])
        : Response.json({ detail: 'error' }, { status });
    });
    render(<CoursesView currentUser={admin} />);
    expect(await screen.findByRole('alert')).toHaveTextContent(message);
    retry = true;
    fireEvent.click(screen.getByRole('button', { name: /retry courses/i }));
    expect(await screen.findByText('Applied Computing')).toBeInTheDocument();
    expect(screen.queryByRole('alert')).toBeNull();
    fireEvent.change(screen.getByPlaceholderText(/search popular/i), { target: { value: 'other' } });
    expect(screen.queryByText('Applied Computing')).toBeNull();
  });
});

const pages = {
  AnalyticsView, AttendanceManagerView, EarlyWarningView, FaceAttendanceView,
  QRAttendanceView, ProgrammesView, StudentERPView, CoursesView,
  CertificatesView, EmploymentView, AIChatModal,
};

describe.each(['admin', 'student'] as const)('%s dashboard', role => {
  for (const [name, View] of Object.entries(pages)) {
    if (role === 'student' && name === 'AttendanceManagerView') continue;
    it(name + ' stays mounted when the API returns an error object', async () => {
      const request = vi.fn(async (_url: string) => Response.json({ detail: 'Unavailable' }, { status: 503 }));
      vi.stubGlobal('fetch', request);
      const props = { currentUser: { ...admin, role }, setActiveTab: vi.fn(), onAttendanceMarked: vi.fn() };
      const { container } = render(<View {...props} />);
      await act(async () => { await new Promise(resolve => setTimeout(resolve, 25)); });
      if (role === 'student') {
        expect(screen.queryByText('Trainer Broadcast View')).toBeNull();
        expect(screen.queryByText('Launch Desktop OpenCV GUI')).toBeNull();
        expect(screen.queryByText('Start continuous attendance')).toBeNull();
        expect(screen.queryByText(/Train LBPH Model/i)).toBeNull();
        expect(request.mock.calls.some(([url]) => /qr\/generate|risk\/students/.test(url))).toBe(false);
      }
      expect(container.textContent?.trim().length).toBeGreaterThan(0);
      expect(screen.queryByText('Something went wrong')).toBeNull();
    });
  }
});

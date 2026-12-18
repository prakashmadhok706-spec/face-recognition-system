import React, { useState, useEffect } from 'react';
import { Navbar } from './components/Navbar';
import { FaceAttendanceView } from './components/FaceAttendanceView';
import { QRAttendanceView } from './components/QRAttendanceView';
import { AnalyticsView } from './components/AnalyticsView';
import { StudentERPView } from './components/StudentERPView';
import { CoursesView } from './components/CoursesView';
import { CertificatesView } from './components/CertificatesView';
import { EmploymentView } from './components/EmploymentView';
import { AIChatModal } from './components/AIChatModal';
import { ProgrammesView } from './components/ProgrammesView';
import { LandingPage } from './components/LandingPage';
import { AttendanceManagerView } from './components/AttendanceManagerView';
import { EarlyWarningView } from './components/EarlyWarningView';
import { fetchHealth, fetchStudents, fetchAdmins, syncOfflineAttendance, fetchMyProfileApi, getAccessToken, clearAuthTokens } from './api';
import { UserProfile } from './types';


const EMPTY_USER: UserProfile = {
  id: 0,
  student_id: '',
  roll_number: '',
  name: 'Guest User',
  email: '',
  role: 'student',
  department: 'General',
  semester: 'Sem 1',
  skills: '',
  avatar: 'https://images.unsplash.com/photo-1535713875002-d1d0cf377fde?w=150'
};

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<string>('dashboard');
  const [allUsers, setAllUsers] = useState<UserProfile[]>([]);
  const [currentUser, setCurrentUser] = useState<UserProfile>(EMPTY_USER);
  const [isAuthenticated, setIsAuthenticated] = useState<boolean>(() => {
    try {
      const saved = sessionStorage.getItem('coopsync_session');
      return !!(saved && getAccessToken());
    } catch {
      return false;
    }
  });
  const [isOnline, setIsOnline] = useState<boolean>(true);
  const [offlineQueue, setOfflineQueue] = useState<any[]>(() => {
    try {
      const saved = localStorage.getItem('coopsync_offline_queue');
      return saved ? JSON.parse(saved) : [];
    } catch {
      return [];
    }
  });
  const [isSyncing, setIsSyncing] = useState<boolean>(false);
  const [systemHealth, setSystemHealth] = useState<any>(null);

  useEffect(() => {
    checkHealth();
    if (isAuthenticated && getAccessToken()) {
      restoreAuthenticatedSession();
    }
    const interval = setInterval(checkHealth, 15000);
    return () => clearInterval(interval);
  }, [isAuthenticated]);

  const restoreAuthenticatedSession = async () => {
    const profile = await fetchMyProfileApi();
    if (profile && profile.id) {
      setCurrentUser({
        id: profile.id,
        student_id: profile.student_id || '',
        roll_number: profile.roll_number || '',
        name: profile.name,
        email: profile.email,
        role: profile.role,
        department: profile.department || 'General',
        semester: profile.semester || 'Sem 1',
        degree: profile.degree,
        skills: profile.skills || '',
        avatar: profile.avatar || EMPTY_USER.avatar,
      });
      await loadUsers(profile.role);
    } else {
      handleLogout();
    }
  };

  const checkHealth = async () => {
    const health = await fetchHealth();
    if (health.status === 'healthy') {
      setIsOnline(true);
      setSystemHealth(health);
    } else {
      setIsOnline(false);
    }
  };

  const loadUsers = async (roleOverride?: string) => {
    const activeRole = roleOverride || currentUser.role;
    if (!getAccessToken()) return;
    try {
      const students = await fetchStudents().catch(() => []);
      const admins = (activeRole === 'admin' || activeRole === 'ncct_admin')
        ? await fetchAdmins().catch(() => [])
        : [];

      const mergedStudents = Array.isArray(students) ? students.map((s: any) => ({
        id: s.id,
        student_id: s.student_id,
        roll_number: s.roll_number,
        name: s.name,
        email: s.email,
        role: 'student' as const,
        department: s.department,
        semester: s.semester,
        skills: s.skills,
        avatar: s.avatar
      })) : [];

      const mergedAdmins = Array.isArray(admins) ? admins.map((a: any) => ({
        id: a.id,
        student_id: a.student_id,
        roll_number: a.roll_number,
        name: a.name,
        email: a.email,
        role: a.role as any,
        department: a.department,
        semester: a.semester,
        degree: a.degree,
        skills: a.skills,
        avatar: a.avatar
      })) : [];

      const merged = [...mergedStudents, ...mergedAdmins];
      setAllUsers(merged);
    } catch (e) {
      console.warn('Error loading users', e);
    }
  };

  const handleSyncOffline = async () => {
    if (offlineQueue.length === 0) return;
    setIsSyncing(true);
    try {
      const res = await syncOfflineAttendance(offlineQueue);
      if (res.success) {
        setOfflineQueue([]);
        localStorage.removeItem('coopsync_offline_queue');
        alert(res.message);
      }
    } catch (e) {
      alert('Could not sync records. Backend may be offline.');
    } finally {
      setIsSyncing(false);
    }
  };

  const handleAttendanceMarked = () => {
    checkHealth();
  };

  const handleLoginSuccess = (user: UserProfile, targetTab?: string) => {
    setCurrentUser(user);
    setIsAuthenticated(true);
    try {
      sessionStorage.setItem('coopsync_session', JSON.stringify({ userId: user.id }));
    } catch {}
    if (targetTab) {
      setActiveTab(targetTab);
    } else if (user.role === 'admin' || user.role === 'ncct_admin' || user.role === 'institution_admin') {
      setActiveTab('dashboard');
    } else {
      setActiveTab('dashboard');
    }
  };

  const handleLogout = () => {
    setIsAuthenticated(false);
    setCurrentUser(EMPTY_USER);
    setAllUsers([]);
    clearAuthTokens();
    try {
      sessionStorage.removeItem('coopsync_session');
    } catch {}
  };

  if (!isAuthenticated) {
    return (
      <LandingPage
        allUsers={allUsers}
        isOnline={isOnline}
        onLoginSuccess={handleLoginSuccess}
      />
    );
  }

  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      {/* Top Navigation */}
      <Navbar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        currentUser={currentUser}
        setCurrentUser={setCurrentUser}
        allUsers={allUsers}
        isOnline={isOnline}
        offlineCount={offlineQueue.length}
        onSyncOffline={handleSyncOffline}
        isSyncing={isSyncing}
        onLogout={handleLogout}
      />

      {/* Main Container */}
      <main style={{
        flex: 1,
        maxWidth: '1440px',
        width: '100%',
        margin: '0 auto',
        padding: '28px 24px 60px 24px'
      }}>
        {activeTab === 'dashboard' && <AnalyticsView currentUser={currentUser} setActiveTab={setActiveTab} />}
        {activeTab === 'attendance-records' && <AttendanceManagerView currentUser={currentUser} />}
        {activeTab === 'early-warning' && <EarlyWarningView currentUser={currentUser} />}
        {activeTab === 'programmes' && <ProgrammesView currentUser={currentUser} />}
        {activeTab === 'face-attendance' && (
          <FaceAttendanceView
            currentUser={currentUser}
            onAttendanceMarked={handleAttendanceMarked}
          />
        )}
        {activeTab === 'qr-attendance' && (
          <QRAttendanceView
            currentUser={currentUser}
            onAttendanceMarked={handleAttendanceMarked}
          />
        )}
        {activeTab === 'students' && <StudentERPView currentUser={currentUser} />}
        {activeTab === 'courses' && <CoursesView currentUser={currentUser} />}
        {activeTab === 'certificates' && <CertificatesView currentUser={currentUser} />}
        {activeTab === 'jobs' && <EmploymentView currentUser={currentUser} />}
        {activeTab === 'ai-assistant' && <AIChatModal currentUser={currentUser} />}
      </main>

      {/* Footer */}
      <footer style={{
        borderTop: '1px solid rgba(255, 255, 255, 0.08)',
        background: 'rgba(10, 13, 24, 0.95)',
        padding: '24px',
        fontSize: '0.8rem',
        color: 'var(--text-muted)'
      }}>
        <div style={{
          maxWidth: '1440px',
          margin: '0 auto',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '12px'
        }}>
          <div>
            <strong style={{ color: '#f8fafc' }}>CoopSync AI Ecosystem</strong> – Smart Education & Cooperative Digital Transformation
            <span style={{ margin: '0 8px' }}>•</span>
            <span style={{ color: '#38bdf8' }}>NCCT Enterprise ERP Platform</span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
            <span>LBPH Face Classifier: <strong style={{ color: systemHealth?.classifier_loaded ? '#10b981' : '#f59e0b' }}>{systemHealth?.classifier_loaded ? 'Model Loaded (15MB)' : 'Active'}</strong></span>
            <span>Dataset: <strong>{systemHealth?.students_count || 10} Enrolled</strong></span>
            <span style={{ color: '#818cf8' }}>Enterprise Ready</span>
          </div>
        </div>
      </footer>
    </div>
  );
};

export default App;

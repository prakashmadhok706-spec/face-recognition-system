import React, { useEffectEvent, useState, useEffect, useRef } from 'react';
import { 
  BookOpen, 
  Plus, 
  Users, 
  Clock, 
  PlayCircle, 
  Sparkles,
  Search,
  GraduationCap,
  Layers,
  X,
  CheckCircle2,
  ExternalLink,
  Play,
} from 'lucide-react';
import { fetchCourses, createCourse, enrollCourseApi, fetchMyEnrollmentsApi, apiFetch, API_BASE, updateModuleProgressApi } from '../api';
import { CourseItem, UserProfile } from '../types';
import confetti from 'canvas-confetti';

const YoutubeIcon: React.FC<{ size?: number; color?: string }> = ({ size = 16, color = '#ef4444' }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" style={{ flexShrink: 0, verticalAlign: 'middle' }}>
    <path d="M22.54 6.42a2.78 2.78 0 0 0-1.94-2C18.88 4 12 4 12 4s-6.88 0-8.6.46a2.78 2.78 0 0 0-1.94 2A29 29 0 0 0 1 11.75a29 29 0 0 0 .46 5.33A2.78 2.78 0 0 0 3.4 19c1.72.46 8.6.46 8.6.46s6.88 0 8.6-.46a2.78 2.78 0 0 0 1.94-2 29 29 0 0 0 .46-5.25 29 29 0 0 0-.46-5.33z" fill={color} />
    <polygon points="9.75 15.02 15.5 11.75 9.75 8.48 9.75 15.02" fill="white" />
  </svg>
);

interface CoursesViewProps {
  currentUser: UserProfile;
}

export const CoursesView: React.FC<CoursesViewProps> = ({ currentUser }) => {
  const [courseError, setCourseError] = useState<string | null>(null);
  const [loadingCourses, setLoadingCourses] = useState(true);
  const [courses, setCourses] = useState<CourseItem[]>([]);
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [selectedCategory, setSelectedCategory] = useState<string>('all');
  
  // Create Course Modal State
  const [showModal, setShowModal] = useState<boolean>(false);
  const [publishing, setPublishing] = useState(false);
  const [publishError, setPublishError] = useState('');
  const draftKey = 'coopsync_course_draft:' + currentUser.email;
  const listRequest = useRef(0);
  const [newTitle, setNewTitle] = useState<string>('');
  const [newCategory, setNewCategory] = useState<string>('Computer Engineering (Core)');
  const [newTrainer] = useState<string>(currentUser.name);
  const [newDuration, setNewDuration] = useState<string>('8 Weeks');
  const [newDesc, setNewDesc] = useState<string>('');
  const [newYtUrl, setNewYtUrl] = useState<string>('');
  const [newThumbnail, setNewThumbnail] = useState<string>('');
  function openCourseForm() {
    setPublishError('');
    try {
      const draft = JSON.parse(sessionStorage.getItem(draftKey) || 'null');
      if (draft?.title && typeof draft.title === 'string') {
        setNewTitle(draft.title);
        setNewCategory(draft.category);
        setNewDuration(draft.duration);
        setNewDesc(draft.description);
        setNewYtUrl(draft.youtube_url);
        setNewThumbnail(draft.thumbnail);
        setPublishError('Draft restored. Check All Courses before publishing again.');
      }
    } catch { /* Storage may be disabled. */ }
    setShowModal(true);
  }
  const [enrollToast, setEnrollToast] = useState<string | null>(null);

  // Extract YouTube Video ID & Thumbnail
  const extractYouTubeId = (url: string): string | null => {
    if (!url || /[?&]list=/.test(url)) return null;
    const match = url.match(/(?:v=|\/|embed\/|youtu\.be\/)([0-9A-Za-z_-]{11})/);
    return match ? match[1] : null;
  };

  const getYouTubeThumbnail = (url: string): string | null => {
    const vidId = extractYouTubeId(url);
    return vidId ? `https://img.youtube.com/vi/${vidId}/hqdefault.jpg` : null;
  };

  // Course Syllabus / Modules Modal State
  const [activeCourseModal, setActiveCourseModal] = useState<CourseItem | null>(null);
  
  // Authoritative LMS Enrollment State from Backend API
  const [enrolledCourses, setEnrolledCourses] = useState<number[]>([]);

  async function loadEnrollments() {
    try {
      const res = await fetchMyEnrollmentsApi();
      if (Array.isArray(res)) {
        const ids = res.map((item: any) => item.course_id);
        setEnrolledCourses(ids);
      }
    } catch (e) {
      console.error('Failed to load student enrollments:', e);
    }
  };

  const onLoadCourses = useEffectEvent(() => loadCourses());


  useEffect(() => {
    let active = true;
    fetchMyEnrollmentsApi().then(items => {
      if (active && Array.isArray(items)) setEnrolledCourses(items.map(item => item.course_id));
    }).catch(error => console.error('Failed to load enrollments:', error));
    return () => { active = false; };
  }, [currentUser.student_id]);

  useEffect(() => {
    onLoadCourses();
  }, []);

  async function loadCourses() {
    const request = ++listRequest.current;
    try {
      const res = await fetchCourses();
      if (request !== listRequest.current) return;
      setCourses(res);
      setCourseError(null);
    } catch (e) {
      if (request !== listRequest.current) return;
      setCourseError(e instanceof Error && !(e instanceof TypeError)
        ? e.message : 'Could not reach the course server. Check your connection.');
    } finally {
      setLoadingCourses(false);
    }
  };

  const handleCreateCourse = async (e: React.FormEvent) => {
    e.preventDefault();
    if (publishing) return;
    if (!newTitle.trim()) {
      setPublishError('Enter a course title.');
      return;
    }
    setPublishing(true);
    setPublishError('');
    const draft = {
      title: newTitle.trim(), category: newCategory, duration: newDuration,
      description: newDesc, youtube_url: newYtUrl, thumbnail: newThumbnail,
    };
    try { sessionStorage.setItem(draftKey, JSON.stringify(draft)); } catch { /* Optional recovery */ }
    try {
      const autoThumb = getYouTubeThumbnail(newYtUrl);
      const thumbToUse = newThumbnail.trim() || autoThumb || '';
      const saved = await createCourse({
        ...draft,
        trainer_name: newTrainer || currentUser.name,
        thumbnail: thumbToUse
      });
      try { sessionStorage.removeItem(draftKey); } catch { /* Optional recovery */ }
      listRequest.current++;
      setCourses(previous => [saved, ...previous.filter(item => item.id !== saved.id)]);
      setCourseError(null);
      setSearchQuery('');
      setSelectedCategory('all');
      setShowModal(false);
      setNewTitle('');
      setNewDesc('');
      setNewYtUrl('');
      setNewThumbnail('');
    } catch (e) {
      setPublishError(e instanceof Error && !(e instanceof TypeError) ? e.message
        : 'Connection interrupted. Check All Courses before trying again.');
    } finally {
      setPublishing(false);
    }
  };

  const handleEnrollCourse = async (courseId: number) => {
    try {
      const res = await enrollCourseApi(courseId);
      if (res && (res.success || res.enrollment)) {
        setEnrolledCourses(prev => Array.from(new Set([...prev, courseId])));
        const course = courses.find(c => c.id === courseId);
        // Enrollment starts LMS progress tracking; verified skills are awarded only upon 100% completion.
        setEnrollToast(`🎉 Enrolled in ${course?.title || 'the course'}! Complete all modules to earn verified skills & certificate.`);
        setTimeout(() => setEnrollToast(null), 6000);
        confetti({ particleCount: 70, spread: 80, origin: { y: 0.6 } });
        await loadEnrollments();
      }
    } catch (e) {
      console.error('Enrollment error:', e);
    }
  };


  const getCourseYouTubeUrl = (course: CourseItem) =>
    /^https?:\/\//i.test(course.youtube_url || '') ? course.youtube_url : undefined;

  const handleStudyCourse = (course: CourseItem) => {
    const url = getCourseYouTubeUrl(course);
    if (url) window.open(url, '_blank', 'noopener,noreferrer');
  };

  const filteredCourses = courses.filter((c) => {
    const query = searchQuery.toLowerCase();
    const matchesSearch = c.title.toLowerCase().includes(query) ||
                          c.description.toLowerCase().includes(query) ||
                          c.trainer_name.toLowerCase().includes(query) ||
                          c.category.toLowerCase().includes(query);
    
    if (!matchesSearch) return false;
    if (selectedCategory === 'all') return true;
    if (selectedCategory === 'ce_core') {
      return c.category.includes('Core') || c.title.includes('DSA') || c.title.includes('Operating') || c.title.includes('Database') || c.title.includes('Object-Oriented');
    }
    if (selectedCategory === 'ai_ml') {
      return c.category.includes('AI') || c.title.includes('Artificial') || c.title.includes('Vision');
    }
    if (selectedCategory === 'systems_security') {
      return c.category.includes('Systems') || c.category.includes('Security') || c.title.includes('Networks') || c.title.includes('Cybersecurity');
    }
    if (selectedCategory === 'dev_cloud') {
      return c.category.includes('Software') || c.category.includes('Cloud') || c.title.includes('Full-Stack') || c.title.includes('DevOps');
    }
    if (selectedCategory === 'coop') {
      return c.category.includes('Cooperative') || c.category.includes('Agri') || c.category.includes('Governance');
    }
    return true;
  });

  const categoriesList = [
    { id: 'all', label: 'All Courses', count: courses.length },
    { id: 'ce_core', label: '💻 Computer Engineering (Core)', count: courses.filter(c => c.category.includes('Core') || c.title.includes('DSA') || c.title.includes('Operating') || c.title.includes('Database') || c.title.includes('Design')).length },
    { id: 'ai_ml', label: '🤖 AI & Machine Learning', count: courses.filter(c => c.category.includes('AI') || c.title.includes('Artificial') || c.title.includes('Vision')).length },
    { id: 'dev_cloud', label: '🌐 Web, Full-Stack & Cloud', count: courses.filter(c => c.category.includes('Software') || c.category.includes('Cloud') || c.title.includes('Full-Stack') || c.title.includes('DevOps')).length },
    { id: 'systems_security', label: '🔒 Systems & Cybersecurity', count: courses.filter(c => c.category.includes('Systems') || c.category.includes('Security') || c.title.includes('Networks') || c.title.includes('Cybersecurity')).length },
    { id: 'coop', label: '🏛️ Cooperative Governance', count: courses.filter(c => c.category.includes('Cooperative') || c.category.includes('Agri') || c.category.includes('Governance')).length }
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      {courseError && (
        <div role="alert" className="glass-panel" style={{ padding: 16 }}>
          {courseError}{' '}
          <button type="button" className="btn-primary" disabled={loadingCourses}
            onClick={() => { setLoadingCourses(true); void loadCourses(); }}>
            Retry courses
          </button>
        </div>
      )}
      {loadingCourses && <p role="status">Loading courses...</p>}
      {/* Banner */}
      <div className="glass-panel" style={{
        padding: '24px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: '16px',
        borderLeft: '4px solid #ef4444'
      }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <h2 style={{ fontSize: '1.6rem', color: '#f8fafc' }}>
              Computer Engineering Curriculum & YouTube Learning Portal
            </h2>
            <span className="badge" style={{ background: 'rgba(239, 68, 68, 0.15)', color: '#f87171', border: '1px solid rgba(239, 68, 68, 0.3)' }}>
              <YoutubeIcon size={12} /> YouTube Video Integrated
            </span>
          </div>
          <p style={{ color: 'var(--text-secondary)', marginTop: '4px', maxWidth: '780px' }}>
            Accredited computer engineering modules integrated directly with high-definition YouTube video lectures. 
            Enroll in any course and tap <b>Study</b> to immediately launch the dedicated lecture video or playlist!
          </p>
        </div>

        {/* Action Header Buttons */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
          {currentUser.role !== 'student' ? (
            <button
            onClick={openCourseForm}
              className="gradient-btn"
              style={{ padding: '10px 18px', fontSize: '0.85rem' }}
            >
              <Plus size={16} /> Create New Course
            </button>
          ) : (
            <span className="badge badge-indigo" style={{ padding: '8px 14px', fontSize: '0.8rem' }}>
              <BookOpen size={14} /> Student Curriculum (Read-Only)
            </span>
          )}
        </div>
      </div>

      {/* Enrollment & Tech Stack Sync Toast Banner */}
      {enrollToast && (
        <div style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          padding: '14px 20px',
          background: 'linear-gradient(135deg, rgba(16, 185, 129, 0.2), rgba(99, 102, 241, 0.2))',
          border: '1px solid #10b981',
          borderRadius: '12px',
          color: '#f8fafc',
          fontSize: '0.88rem',
          boxShadow: '0 4px 20px rgba(16, 185, 129, 0.2)',
          animation: 'fadeIn 0.3s ease'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <Sparkles size={18} color="#34d399" />
            <span>{enrollToast}</span>
          </div>
          <button
            onClick={() => setEnrollToast(null)}
            style={{
              background: 'transparent',
              border: 'none',
              color: '#f8fafc',
              cursor: 'pointer',
              fontWeight: 700,
              fontSize: '1rem',
              padding: '0 4px'
            }}
          >
            ✕
          </button>
        </div>
      )}

      {/* Filter Tabs and Search Bar */}
      <div style={{
        display: 'flex',
        flexDirection: 'column',
        gap: '14px',
        background: 'rgba(15, 23, 42, 0.4)',
        padding: '16px 20px',
        borderRadius: '12px',
        border: '1px solid rgba(255, 255, 255, 0.08)'
      }}>
        {/* Category Pills */}
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', overflowX: 'auto', paddingBottom: '4px' }}>
          {categoriesList.map(cat => (
            <button
              key={cat.id}
              onClick={() => setSelectedCategory(cat.id)}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
                padding: '8px 14px',
                borderRadius: '8px',
                fontSize: '0.8rem',
                fontWeight: 500,
                cursor: 'pointer',
                whiteSpace: 'nowrap',
                transition: 'all 0.2s ease',
                background: selectedCategory === cat.id ? 'linear-gradient(135deg, #6366f1, #4f46e5)' : 'rgba(255, 255, 255, 0.05)',
                color: selectedCategory === cat.id ? '#ffffff' : 'var(--text-secondary)',
                border: selectedCategory === cat.id ? '1px solid #818cf8' : '1px solid rgba(255, 255, 255, 0.1)',
                boxShadow: selectedCategory === cat.id ? '0 4px 12px rgba(99, 102, 241, 0.3)' : 'none'
              }}
            >
              <span>{cat.label}</span>
              <span style={{
                background: selectedCategory === cat.id ? 'rgba(255,255,255,0.2)' : 'rgba(255,255,255,0.08)',
                padding: '2px 6px',
                borderRadius: '10px',
                fontSize: '0.7rem'
              }}>
                {cat.count}
              </span>
            </button>
          ))}
        </div>

        {/* Search Bar */}
        <div style={{
          position: 'relative',
          display: 'flex',
          alignItems: 'center',
          background: 'rgba(255, 255, 255, 0.04)',
          border: '1px solid rgba(255, 255, 255, 0.1)',
          borderRadius: '10px',
          padding: '6px 14px'
        }}>
          <Search size={16} color="var(--text-muted)" />
          <input
            type="text"
            placeholder="Search popular computer engineering courses by title, topic, or professor..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            style={{
              background: 'transparent',
              border: 'none',
              color: '#f8fafc',
              padding: '6px 10px',
              fontSize: '0.85rem',
              outline: 'none',
              flex: 1
            }}
          />
          {searchQuery && (
            <button
              onClick={() => setSearchQuery('')}
              style={{ background: 'transparent', border: 'none', color: 'var(--text-muted)', cursor: 'pointer', fontSize: '0.85rem' }}
            >
              ✕
            </button>
          )}
        </div>
      </div>

      {/* Courses Grid */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))',
        gap: '24px'
      }}>
        {filteredCourses.map((course) => {
          const isEnrolled = enrolledCourses.includes(course.id);
          const isPopularCE = course.category.includes('Computer Engineering') || course.title.includes('DSA') || course.title.includes('Operating') || course.title.includes('Deep Learning');

          return (
            <div key={course.id} className="glass-card-interactive" style={{ overflow: 'hidden', display: 'flex', flexDirection: 'column', position: 'relative' }}>
              {/* Thumbnail with YouTube Link Overlay */}
              <div style={{ position: 'relative', height: '180px', width: '100%', overflow: 'hidden', background: '#0a0f1d' }}>
                <img
                  src={course.thumbnail || 'https://images.unsplash.com/photo-1516321318423-f06f85e504b3?w=600'}
                  alt={course.title}
                  onError={(e) => {
                    if (!e.currentTarget.src.endsWith('/course-placeholder.svg')) {
                      e.currentTarget.src = '/course-placeholder.svg';
                    }
                  }}
                  style={{ width: '100%', height: '100%', objectFit: 'cover', transition: 'transform 0.3s ease' }}
                />
                <span className="badge badge-indigo" style={{ position: 'absolute', top: '12px', left: '12px', backdropFilter: 'blur(8px)' }}>
                  {course.category}
                </span>

                {isPopularCE && (
                  <span className="badge badge-emerald" style={{ position: 'absolute', top: '12px', right: '12px', backdropFilter: 'blur(8px)', fontSize: '0.68rem' }}>
                    <Sparkles size={10} /> Popular CE Course
                  </span>
                )}

                {/* Direct YouTube Link Badge */}
                <a
                  href={getCourseYouTubeUrl(course)}
                  target="_blank"
                  rel="noopener noreferrer"
                  onClick={(e) => e.stopPropagation()}
                  style={{
                    position: 'absolute',
                    bottom: '10px',
                    right: '10px',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '5px',
                    background: 'rgba(15, 23, 42, 0.88)',
                    backdropFilter: 'blur(8px)',
                    border: '1px solid rgba(239, 68, 68, 0.55)',
                    borderRadius: '20px',
                    padding: '4px 10px',
                    color: '#ffffff',
                    fontSize: '0.72rem',
                    fontWeight: 600,
                    textDecoration: 'none',
                    boxShadow: '0 4px 12px rgba(0,0,0,0.5)',
                    transition: 'all 0.2s ease',
                    zIndex: 2
                  }}
                  onMouseEnter={(e) => {
                    e.currentTarget.style.background = 'rgba(220, 38, 38, 0.95)';
                    e.currentTarget.style.borderColor = '#ef4444';
                    e.currentTarget.style.transform = 'scale(1.05)';
                  }}
                  onMouseLeave={(e) => {
                    e.currentTarget.style.background = 'rgba(15, 23, 42, 0.88)';
                    e.currentTarget.style.borderColor = 'rgba(239, 68, 68, 0.55)';
                    e.currentTarget.style.transform = 'scale(1)';
                  }}
                  title="Open YouTube video lecture"
                >
                  <YoutubeIcon size={14} color="#ef4444" />
                  <span>YouTube Link</span>
                  <ExternalLink size={10} />
                </a>
              </div>

              {/* Content */}
              <div style={{ padding: '20px', display: 'flex', flexDirection: 'column', flex: 1, gap: '12px' }}>
                <h3 style={{ fontSize: '1.15rem', color: '#f8fafc', lineHeight: 1.3, fontWeight: 600 }}>
                  {course.title}
                </h3>
                
                <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', flex: 1, lineHeight: 1.5 }}>
                  {course.description}
                </p>

                {/* Trainer & Academic Meta */}
                <div style={{ fontSize: '0.78rem', color: '#93c5fd', display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <GraduationCap size={14} /> Instructor: <b>{course.trainer_name}</b>
                </div>

                {/* Meta row */}
                <div style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  fontSize: '0.75rem',
                  color: 'var(--text-muted)',
                  borderTop: '1px solid rgba(255, 255, 255, 0.05)',
                  paddingTop: '10px'
                }}>
                  <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <Users size={12} color="#38bdf8" /> {course.enrolled_count + (isEnrolled ? 1 : 0)} Students Enrolled
                  </span>
                  <span style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>
                    <Clock size={12} color="#a855f7" /> {course.duration}
                  </span>
                </div>

                {/* Progress */}
                <div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', marginBottom: '4px' }}>
                    <span style={{ color: 'var(--text-muted)' }}>Your progress</span>
                    <span style={{ color: '#10b981', fontWeight: 600 }}>{course.progress_percentage}%</span>
                  </div>
                  <div style={{ height: '6px', background: 'rgba(255,255,255,0.1)', borderRadius: '3px', overflow: 'hidden' }}>
                    <div style={{
                      width: `${course.progress_percentage}%`,
                      height: '100%',
                      background: 'linear-gradient(90deg, #6366f1, #10b981)'
                    }} />
                  </div>
                </div>

                {/* Action Buttons: View Syllabus + Enroll / Study on YouTube */}
                <div style={{ display: 'flex', gap: '8px', marginTop: '6px' }}>
                  <button
                    className="gradient-btn"
                    style={{ flex: 1, padding: '8px 12px', fontSize: '0.78rem', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '6px' }}
                    onClick={() => setActiveCourseModal(course)}
                  >
                    <PlayCircle size={14} /> Syllabus ({course.modules_count})
                  </button>

                  {/* Enroll OR Study on YouTube Button */}
                  {isEnrolled ? (
                    <button
                      onClick={() => handleStudyCourse(course)}
                      style={{
                        padding: '8px 14px',
                        borderRadius: '8px',
                        fontSize: '0.78rem',
                        fontWeight: 700,
                        cursor: 'pointer',
                        border: 'none',
                        background: 'linear-gradient(135deg, #ef4444, #dc2626)',
                        color: '#ffffff',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '6px',
                        boxShadow: '0 4px 14px rgba(239, 68, 68, 0.45)',
                        transition: 'transform 0.15s ease'
                      }}
                      title="Tap to open YouTube video lecture"
                    >
                      <YoutubeIcon size={15} />
                      Study ▶
                    </button>
                  ) : (
                    <button
                      onClick={() => handleEnrollCourse(course.id)}
                      style={{
                        padding: '8px 14px',
                        borderRadius: '8px',
                        fontSize: '0.78rem',
                        fontWeight: 600,
                        cursor: 'pointer',
                        border: '1px solid rgba(255, 255, 255, 0.15)',
                        background: 'rgba(255, 255, 255, 0.05)',
                        color: '#f8fafc',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '4px',
                        transition: 'all 0.2s ease'
                      }}
                    >
                      Enroll
                    </button>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {!loadingCourses && !courseError && filteredCourses.length === 0 && (
        <div style={{
          textAlign: 'center',
          padding: '60px 20px',
          background: 'rgba(255,255,255,0.02)',
          borderRadius: '12px',
          border: '1px dashed rgba(255,255,255,0.1)'
        }}>
          <BookOpen size={40} color="var(--text-muted)" style={{ margin: '0 auto 12px auto' }} />
          <h4 style={{ color: '#f8fafc', fontSize: '1.1rem' }}>No Courses Found</h4>
          <p style={{ color: 'var(--text-secondary)', fontSize: '0.85rem', marginTop: '4px' }}>
            No courses matched your search query "{searchQuery}". Try selecting "All Courses" or searching for "DSA", "OS", or "AI".
          </p>
        </div>
      )}

      {/* Course Syllabus & YouTube Lectures Detailed Modal */}
      {activeCourseModal && (
        <div style={{
          position: 'fixed',
          inset: 0,
          background: 'rgba(0,0,0,0.85)',
          backdropFilter: 'blur(8px)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          zIndex: 120,
          padding: '20px'
        }}>
          <div className="glass-panel" style={{
            maxWidth: '700px',
            width: '100%',
            maxHeight: '90vh',
            overflowY: 'auto',
            padding: '28px',
            background: '#0b1120',
            border: '1px solid rgba(99, 102, 241, 0.3)',
            boxShadow: '0 25px 50px rgba(0, 0, 0, 0.6)'
          }}>
            {/* Modal Header */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '16px' }}>
              <div>
                <span className="badge badge-indigo" style={{ marginBottom: '6px' }}>
                  {activeCourseModal.category}
                </span>
                <h3 style={{ fontSize: '1.35rem', color: '#f8fafc', fontWeight: 700, margin: '4px 0' }}>
                  {activeCourseModal.title}
                </h3>
                <p style={{ fontSize: '0.82rem', color: '#93c5fd' }}>
                  Instructor: <b>{activeCourseModal.trainer_name}</b> • Duration: <b>{activeCourseModal.duration}</b>
                </p>
              </div>
              <button
                onClick={() => setActiveCourseModal(null)}
                style={{
                  background: 'rgba(255,255,255,0.06)',
                  border: 'none',
                  borderRadius: '50%',
                  width: '32px',
                  height: '32px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: '#cbd5e1',
                  cursor: 'pointer'
                }}
              >
                <X size={18} />
              </button>
            </div>

            {/* YouTube Study Banner in Modal */}
            <div style={{
              background: 'linear-gradient(135deg, rgba(239, 68, 68, 0.15), rgba(185, 28, 28, 0.25))',
              border: '1px solid rgba(239, 68, 68, 0.4)',
              borderRadius: '12px',
              padding: '16px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: '12px',
              marginBottom: '18px'
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                <div style={{
                  width: '44px',
                  height: '44px',
                  borderRadius: '10px',
                  background: '#ef4444',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: 'white',
                  boxShadow: '0 4px 12px rgba(239, 68, 68, 0.4)'
                }}>
                  <YoutubeIcon size={26} />
                </div>
                <div>
                  <h4 style={{ fontSize: '0.96rem', color: '#ffffff', margin: 0, fontWeight: 700 }}>
                    Official Video Lecture & Tutorial
                  </h4>
                  <p style={{ fontSize: '0.78rem', color: '#fca5a5', margin: '2px 0 0 0' }}>
                    High-definition full course on YouTube • Stream directly on any device
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={() => {
                  handleEnrollCourse(activeCourseModal.id);
                  handleStudyCourse(activeCourseModal);
                }}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '6px',
                  background: '#ef4444',
                  color: 'white',
                  border: 'none',
                  borderRadius: '8px',
                  padding: '9px 16px',
                  fontSize: '0.82rem',
                  fontWeight: 700,
                  cursor: 'pointer',
                  boxShadow: '0 4px 14px rgba(239, 68, 68, 0.45)'
                }}
              >
                <Play size={13} fill="white" />
                Study on YouTube
                <ExternalLink size={13} />
              </button>
            </div>

            {/* Course Overview Banner */}
            <div style={{
              background: 'rgba(99, 102, 241, 0.08)',
              border: '1px solid rgba(99, 102, 241, 0.2)',
              borderRadius: '10px',
              padding: '14px',
              marginBottom: '20px'
            }}>
              <p style={{ fontSize: '0.85rem', color: '#e2e8f0', lineHeight: 1.5, margin: 0 }}>
                {activeCourseModal.description}
              </p>
            </div>

            <Syllabus key={activeCourseModal.id} courseId={activeCourseModal.id}
              enrolled={enrolledCourses.includes(activeCourseModal.id)}
              onChange={loadCourses} />

            {/* Modal Footer */}
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
              <button
                type="button"
                onClick={() => setActiveCourseModal(null)}
                style={{
                  background: 'transparent',
                  border: '1px solid rgba(255,255,255,0.15)',
                  color: '#f8fafc',
                  padding: '9px 18px',
                  borderRadius: '8px',
                  fontSize: '0.85rem',
                  cursor: 'pointer'
                }}
              >
                Close
              </button>

              {enrolledCourses.includes(activeCourseModal.id) ? (
                <button
                  type="button"
                  onClick={() => handleStudyCourse(activeCourseModal)}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '6px',
                    background: 'linear-gradient(135deg, #ef4444, #dc2626)',
                    color: 'white',
                    border: 'none',
                    borderRadius: '8px',
                    padding: '9px 20px',
                    fontSize: '0.85rem',
                    fontWeight: 700,
                    cursor: 'pointer',
                    boxShadow: '0 4px 14px rgba(239, 68, 68, 0.45)'
                  }}
                >
                  <YoutubeIcon size={16} />
                  Study Now on YouTube ▶
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    handleEnrollCourse(activeCourseModal.id);
                    handleStudyCourse(activeCourseModal);
                  }}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '6px',
                    background: 'linear-gradient(135deg, #ef4444, #dc2626)',
                    color: 'white',
                    border: 'none',
                    borderRadius: '8px',
                    padding: '9px 20px',
                    fontSize: '0.85rem',
                    fontWeight: 700,
                    cursor: 'pointer',
                    boxShadow: '0 4px 14px rgba(239, 68, 68, 0.45)'
                  }}
                >
                  <YoutubeIcon size={16} />
                  Enroll & Study on YouTube ▶
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Create Course Modal */}
      {showModal && (
        <div style={{
          position: 'fixed',
          inset: 0,
          background: 'rgba(0,0,0,0.7)',
          backdropFilter: 'blur(8px)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          zIndex: 100,
          padding: '16px'
        }}>
          <div className="glass-panel" style={{
            maxWidth: '520px',
            width: '100%',
            padding: '28px',
            background: '#0f172a',
            border: '1px solid rgba(255,255,255,0.15)'
          }}>
            <h3 style={{ fontSize: '1.3rem', marginBottom: '16px' }}>Create Engineering Course</h3>
            <form onSubmit={handleCreateCourse} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
              <div>
                <label style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Course Title</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Distributed Operating Systems"
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  style={{
                    width: '100%',
                    padding: '10px 12px',
                    borderRadius: '8px',
                    background: 'rgba(0,0,0,0.3)',
                    border: '1px solid rgba(255,255,255,0.1)',
                    color: '#fff',
                    marginTop: '4px'
                  }}
                />
              </div>

              <div>
                <label style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Category</label>
                <select
                  value={newCategory}
                  onChange={(e) => setNewCategory(e.target.value)}
                  style={{
                    width: '100%',
                    padding: '10px 12px',
                    borderRadius: '8px',
                    background: '#0b1120',
                    border: '1px solid rgba(255,255,255,0.1)',
                    color: '#fff',
                    marginTop: '4px',
                    outline: 'none'
                  }}
                >
                  <option value="Computer Engineering (Core)">Computer Engineering (Core)</option>
                  <option value="Computer Engineering (AI/ML)">Computer Engineering (AI/ML)</option>
                  <option value="Computer Engineering (Software Dev)">Computer Engineering (Software Dev)</option>
                  <option value="Computer Engineering (Systems)">Computer Engineering (Systems)</option>
                  <option value="Computer Engineering (Security)">Computer Engineering (Security)</option>
                  <option value="Computer Engineering (Cloud/DevOps)">Computer Engineering (Cloud/DevOps)</option>
                  <option value="Cooperative Governance">Cooperative Governance</option>
                </select>
              </div>

              <div>
                <label style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>YouTube Video / Playlist URL</label>
                <div style={{ position: 'relative' }}>
                  <input
                    type="url"
                    placeholder="e.g. https://www.youtube.com/watch?v=..."
                    value={newYtUrl}
                    onChange={(e) => {
                      const url = e.target.value;
                      setNewYtUrl(url);
                      const autoThumb = getYouTubeThumbnail(url);
                      if (autoThumb) {
                        setNewThumbnail(autoThumb);
                      }
                    }}
                    style={{
                      width: '100%',
                      padding: '10px 12px 10px 36px',
                      borderRadius: '8px',
                      background: 'rgba(0,0,0,0.3)',
                      border: '1px solid rgba(255,255,255,0.1)',
                      color: '#fff',
                      marginTop: '4px'
                    }}
                  />
                  <div style={{ position: 'absolute', left: '10px', top: '14px', pointerEvents: 'none' }}>
                    <YoutubeIcon size={16} />
                  </div>
                </div>
              </div>

              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <label style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Course Cover Image / Thumbnail URL</label>
                  {(newThumbnail || getYouTubeThumbnail(newYtUrl)) && (
                    <span style={{ fontSize: '0.7rem', color: '#34d399', display: 'flex', alignItems: 'center', gap: '3px' }}>
                      <CheckCircle2 size={12} /> Image Preview Ready
                    </span>
                  )}
                </div>
                <input
                  type="url"
                  placeholder="https://... or automatically fetched from YouTube link above"
                  value={newThumbnail}
                  onChange={(e) => setNewThumbnail(e.target.value)}
                  style={{
                    width: '100%',
                    padding: '10px 12px',
                    borderRadius: '8px',
                    background: 'rgba(0,0,0,0.3)',
                    border: '1px solid rgba(255,255,255,0.1)',
                    color: '#fff',
                    marginTop: '4px'
                  }}
                />

                {/* Live Thumbnail Preview & Quick Presets */}
                <div style={{ marginTop: '8px', display: 'flex', gap: '12px', alignItems: 'center' }}>
                  <div style={{
                    width: '90px',
                    height: '52px',
                    borderRadius: '6px',
                    overflow: 'hidden',
                    background: '#1e293b',
                    border: '1px solid rgba(255,255,255,0.15)',
                    flexShrink: 0
                  }}>
                    <img
                      src={newThumbnail || getYouTubeThumbnail(newYtUrl) || 'https://images.unsplash.com/photo-1516321318423-f06f85e504b3?w=500'}
                      alt="Thumbnail Preview"
                      onError={(e) => {
                        if (!e.currentTarget.src.endsWith('/course-placeholder.svg')) {
                          e.currentTarget.src = '/course-placeholder.svg';
                        }
                      }}
                      style={{ width: '100%', height: '100%', objectFit: 'cover' }}
                    />
                  </div>

                  <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', flex: 1 }}>
                    <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>Image Presets:</span>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '5px' }}>
                      <button
                        type="button"
                        onClick={() => setNewThumbnail('https://images.unsplash.com/photo-1555255707-c07966088b7b?w=600')}
                        style={{ padding: '3px 8px', fontSize: '0.68rem', borderRadius: '4px', background: 'rgba(255,255,255,0.06)', border: '1px solid rgba(255,255,255,0.1)', color: '#38bdf8', cursor: 'pointer' }}
                      >
                        🤖 AI / CV
                      </button>
                      <button
                        type="button"
                        onClick={() => setNewThumbnail('https://images.unsplash.com/photo-1517694712202-14dd9538aa97?w=600')}
                        style={{ padding: '3px 8px', fontSize: '0.68rem', borderRadius: '4px', background: 'rgba(255,255,255,0.06)', border: '1px solid rgba(255,255,255,0.1)', color: '#a78bfa', cursor: 'pointer' }}
                      >
                        💻 Web / App
                      </button>
                      <button
                        type="button"
                        onClick={() => setNewThumbnail('https://images.unsplash.com/photo-1550751827-4bd374c3f58b?w=600')}
                        style={{ padding: '3px 8px', fontSize: '0.68rem', borderRadius: '4px', background: 'rgba(255,255,255,0.06)', border: '1px solid rgba(255,255,255,0.1)', color: '#f87171', cursor: 'pointer' }}
                      >
                        🔒 Security
                      </button>
                      <button
                        type="button"
                        onClick={() => setNewThumbnail('https://images.unsplash.com/photo-1451187580459-43490279c0fa?w=600')}
                        style={{ padding: '3px 8px', fontSize: '0.68rem', borderRadius: '4px', background: 'rgba(255,255,255,0.06)', border: '1px solid rgba(255,255,255,0.1)', color: '#34d399', cursor: 'pointer' }}
                      >
                        ☁️ Cloud
                      </button>
                    </div>
                  </div>
                </div>
              </div>

              <div>
                <label style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Duration</label>
                <input
                  type="text"
                  value={newDuration}
                  onChange={(e) => setNewDuration(e.target.value)}
                  style={{
                    width: '100%',
                    padding: '10px 12px',
                    borderRadius: '8px',
                    background: 'rgba(0,0,0,0.3)',
                    border: '1px solid rgba(255,255,255,0.1)',
                    color: '#fff',
                    marginTop: '4px'
                  }}
                />
              </div>

              <div>
                <label style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Description</label>
                <textarea
                  rows={3}
                  value={newDesc}
                  onChange={(e) => setNewDesc(e.target.value)}
                  placeholder="Course syllabus and engineering objectives..."
                  style={{
                    width: '100%',
                    padding: '10px 12px',
                    borderRadius: '8px',
                    background: 'rgba(0,0,0,0.3)',
                    border: '1px solid rgba(255,255,255,0.1)',
                    color: '#fff',
                    marginTop: '4px'
                  }}
                />
              </div>

              <div style={{ display: 'flex', gap: '10px', marginTop: '10px' }}>
                <button
                  type="button"
                  disabled={publishing}
                  onClick={() => {
                    try { sessionStorage.removeItem(draftKey); } catch { /* Optional recovery */ }
                    setShowModal(false);
                  }}
                  style={{
                    flex: 1,
                    padding: '10px',
                    borderRadius: '8px',
                    border: '1px solid rgba(255,255,255,0.1)',
                    background: 'transparent',
                    color: 'var(--text-secondary)',
                    cursor: 'pointer'
                  }}
                >
                  Cancel
                </button>
                <button type="submit" disabled={publishing} className="gradient-btn" style={{ flex: 1, padding: '10px' }}>
                  {publishing ? 'Publishing...' : 'Publish Course'}
                </button>
              </div>
              {publishError && <div role="alert" style={{ color: '#fbbf24' }}>{publishError}</div>}
            </form>
          </div>
        </div>
      )}
    </div>
  );
};


type Lecture = {
  module_id: number;
  title: string;
  url?: string;
  thumbnail?: string;
  duration?: number;
  is_completed: boolean;
};

function durationLabel(seconds: number) {
  const total = Math.floor(seconds);
  const minutes = Math.floor(total / 60);
  return [Math.floor(minutes / 60), minutes % 60, total % 60]
    .slice(minutes >= 60 ? 0 : 1)
    .map((n, i) => i ? String(n).padStart(2, '0') : String(n)).join(':');
}

function Syllabus({ courseId, enrolled, onChange }: {
  courseId: number; enrolled: boolean; onChange: () => Promise<void>;
}) {
  const [items, setItems] = useState<Lecture[] | null>(null);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  const [saving, setSaving] = useState(false);
  useEffect(() => {
    let active = true;
    async function load() {
      const response = await apiFetch(API_BASE + '/courses/' + courseId + '/syllabus');
      const data = await response.json();
      if (!response.ok || !Array.isArray(data)) {
        throw new Error(typeof data?.detail === 'string' ? data.detail : 'Unable to load lectures.');
      }
      if (active) setItems(data);
    }
    load().catch(err => { if (active) setError(err.message); });
    return () => { active = false; };
  }, [courseId, attempt, enrolled]);

  async function toggle(item: Lecture) {
    setSaving(true);
    setError('');
    try {
      const result = await updateModuleProgressApi(courseId, item.module_id, { is_completed: !item.is_completed });
      if (!result?.success) {
        setError('Progress could not be saved. Please try again.');
        return;
      }
      setItems(rows => rows?.map(row => row.module_id === item.module_id
        ? { ...row, is_completed: result.module.is_completed } : row) ?? null);
      await onChange();
    } finally {
      setSaving(false);
    }
  }

  return <section>
    <h3><Layers size={16} color="#818cf8" /> Video lectures {items && '(' + items.length + ')'}</h3>
    {error && <p role="alert">{error} <button onClick={() => { setError(''); setAttempt(n => n + 1); }}>Retry</button></p>}
    {!items && !error && <p>Loading lectures...</p>}
    {items?.length === 0 && <p>No lectures have been added yet.</p>}
    {enrolled && !!items?.length && <p>{items.filter(i => i.is_completed).length} of {items.length} completed</p>}
    {items?.map(item => <article key={item.module_id} style={{
      display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap', padding: '14px 0',
      borderBottom: '1px solid rgba(148,163,184,.23)'
    }}>
      <span style={{ color: '#a5b4fc' }}>{item.module_id}</span>
      {item.thumbnail && <img loading="lazy" src={item.thumbnail} alt="" width="96" height="54"
        style={{ objectFit: 'cover', borderRadius: 6 }} />}
      <div style={{ flex: '1 1 210px', overflowWrap: 'anywhere' }}>
        {item.url && /^https?:\/\//i.test(item.url)
          ? <a href={item.url} target="_blank" rel="noopener noreferrer" style={{ color: '#e0e7ff', fontWeight: 600 }}>
              {item.title} <ExternalLink size={13} />
            </a> : item.title}
        <div style={{ color: '#94a3b8', fontSize: '0.85rem', marginTop: 5 }}>
          {item.duration != null && durationLabel(item.duration)}
          {item.is_completed && <strong style={{ color: '#34d399' }}> Completed</strong>}
        </div>
      </div>
      {enrolled && <button type="button" disabled={saving} onClick={() => toggle(item)}
        style={{ padding: '8px 12px', borderRadius: 8, background: '#252b50', border: '1px solid #464f93', color: '#e0e7ff', cursor: 'pointer' }}>
        {item.is_completed ? 'Undo' : 'Mark complete'}
      </button>}
    </article>)}
  </section>;
}

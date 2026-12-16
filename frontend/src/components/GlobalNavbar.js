'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useAuth, API_BASE_URL } from '@/providers/AuthProvider';
import { useEmbedded } from '@/components/EmbeddedContext';
import AdminNotifications from '@/components/AdminNotifications';
import { NAV_ITEMS } from '@/components/navItems';

// A top-level menu item's padding: the sides narrow on a small window (12px
// from 1440px wide, 4px at 1280px) so the labels fit on one line.
const ITEM_PAD = '8px clamp(4px, calc((100vw - 1200px) / 20), 12px)';

export default function GlobalNavbar() {
  const [openDropdown, setOpenDropdown] = useState(null);
  const [expandedGroup, setExpandedGroup] = useState(null);
  const { user, logout } = useAuth();
  const router = useRouter();
  // Inside a grouped page's tab the group page already has a navbar.
  const embedded = useEmbedded();

  const handleLogout = async () => {
    await logout();
    setOpenDropdown(null);
    router.push('/');
  };

  const navItems = NAV_ITEMS;

  if (embedded) return null;

  return (
    <nav style={{
      position: 'sticky',
      top: 0,
      zIndex: 100,
      borderBottom: '1px solid #dadce0',
      backgroundColor: '#ffffff',
      padding: '0'
    }}>
      <div style={{ maxWidth: '1600px', margin: '0 auto', padding: '0 32px' }}>
        <div style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          height: '72px'
        }}>
          {/* Logo & Brand */}
          <Link href="/" style={{ textDecoration: 'none', display: 'flex', alignItems: 'center', gap: '12px' }}>
            <div style={{
              width: '40px',
              height: '40px',
              borderRadius: '8px',
              backgroundColor: '#1a73e8',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontWeight: '900',
              fontSize: '22px',
              cursor: 'pointer'
            }}>
              📊
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '2px' }}>
              <span style={{ fontSize: '15pt', fontWeight: '900', letterSpacing: '-0.01em', color: '#202124', whiteSpace: 'nowrap' }}>
                SAIL MIS
              </span>
              <span style={{ fontSize: '9pt', color: '#5f6368', fontWeight: '600' }}>Portal</span>
            </div>
          </Link>

          {/* Desktop Navigation Menu */}
          <div style={{
            display: 'flex',
            // Labels stay on one line; the spacing gives way instead on a
            // narrow window (full 24px / 40px from about 1600px wide).
            whiteSpace: 'nowrap',
            gap: 'clamp(2px, calc((100vw - 1300px) / 12), 24px)',
            alignItems: 'center',
            marginLeft: 'clamp(8px, calc((100vw - 1300px) / 8), 40px)'
          }}>
            {navItems.map((item, idx) => {
              const hasDropdown = !!(item.submenu || item.groups);
              return (
              // The bottom padding bridges the gap to the dropdown; every item
              // gets the same padding so plain links line up with the menus.
              <div key={idx} style={{ position: 'relative', padding: '8px 0' }}
                onMouseEnter={() => {
                  if (!hasDropdown) return;
                  setOpenDropdown(idx);
                  if (item.groups) setExpandedGroup(0);
                }}
                onMouseLeave={() => {
                  if (!hasDropdown) return;
                  setOpenDropdown(null);
                  setExpandedGroup(null);
                }}
              >
                {hasDropdown ? (
                  <div
                    style={{
                      cursor: 'pointer',
                      padding: ITEM_PAD,
                      borderRadius: '6px',
                      transition: 'all 0.2s ease',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '6px',
                      color: openDropdown === idx ? '#1a73e8' : '#202124',
                      backgroundColor: openDropdown === idx ? 'rgba(26, 115, 232, 0.08)' : 'transparent'
                    }}
                  >
                    <span>{item.icon}</span>
                    <span style={{ fontSize: '12pt', fontWeight: '600' }}>{item.label}</span>
                    <svg
                      width="14"
                      height="14"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2.5"
                      style={{
                        transform: openDropdown === idx ? 'rotate(180deg)' : 'rotate(0deg)',
                        transition: 'transform 0.2s ease'
                      }}
                    >
                      <polyline points="6 9 12 15 18 9"></polyline>
                    </svg>
                  </div>
                ) : (
                  <Link href={item.link} style={{ textDecoration: 'none' }}>
                    <div style={{
                      cursor: 'pointer',
                      padding: ITEM_PAD,
                      borderRadius: '6px',
                      transition: 'all 0.2s ease',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '6px',
                      color: '#202124',
                      fontSize: '12pt',
                      fontWeight: '600'
                    }}
                    onMouseEnter={(e) => {
                      e.currentTarget.style.backgroundColor = 'rgba(26, 115, 232, 0.08)';
                      e.currentTarget.style.color = '#1a73e8';
                    }}
                    onMouseLeave={(e) => {
                      e.currentTarget.style.backgroundColor = 'transparent';
                      e.currentTarget.style.color = '#202124';
                    }}
                    >
                      <span>{item.icon}</span>
                      {item.label}
                    </div>
                  </Link>
                )}

                {/* Dropdown Menu — flat submenu (Reports, Highlights, etc.) */}
                {item.submenu && openDropdown === idx && (
                  <div style={{
                    position: 'absolute',
                    top: '100%',
                    left: '0',
                    backgroundColor: '#f8f9fa',
                    border: '1px solid #dadce0',
                    borderRadius: '8px',
                    overflow: 'hidden',
                    overflowY: 'auto',
                    maxHeight: 'calc(100vh - 100px)',
                    minWidth: '280px',
                    boxShadow: '0 1px 3px rgba(60,64,67,.3), 0 4px 8px 3px rgba(60,64,67,.15)'
                  }}
                  >
                    {item.submenu.map((subitem, subidx) => {
                      if (subitem.type === 'group') {
                        return (
                          <div key={subidx} style={{
                            padding: '10px 18px 6px',
                            marginTop: subidx > 0 ? '4px' : '0',
                            fontSize: '9.5pt',
                            fontWeight: 700,
                            color: '#5f6368',
                            textTransform: 'uppercase',
                            letterSpacing: '0.04em',
                            backgroundColor: '#eef1f4',
                            borderTop: subidx > 0 ? '1px solid #e8eaed' : 'none',
                            borderBottom: '1px solid #e8eaed',
                          }}>
                            {subitem.groupLabel}
                          </div>
                        );
                      }
                      const nextIsGroupOrEnd = subidx === item.submenu.length - 1
                        || item.submenu[subidx + 1]?.type === 'group';
                      return (
                        <Link key={subidx} href={subitem.link} style={{ textDecoration: 'none' }}>
                          <div style={{
                            padding: '13px 18px',
                            borderBottom: nextIsGroupOrEnd ? 'none' : '1px solid #e8eaed',
                            color: '#202124',
                            cursor: 'pointer',
                            display: 'flex',
                            alignItems: 'center',
                            gap: '10px',
                            fontSize: '12pt',
                            transition: 'all 0.2s ease'
                          }}
                          onMouseEnter={(e) => {
                            e.currentTarget.style.backgroundColor = 'rgba(26, 115, 232, 0.1)';
                            e.currentTarget.style.color = '#1a73e8';
                            e.currentTarget.style.paddingLeft = '20px';
                          }}
                          onMouseLeave={(e) => {
                            e.currentTarget.style.backgroundColor = 'transparent';
                            e.currentTarget.style.color = '#202124';
                            e.currentTarget.style.paddingLeft = '16px';
                          }}
                          >
                            <span style={{ fontSize: '14px' }}>{subitem.icon}</span>
                            {subitem.label}
                          </div>
                        </Link>
                      );
                    })}
                  </div>
                )}

                {/* Dropdown Menu — grouped flyout (Data Entry): group headers
                    sit in a fixed-position left column that never moves or
                    resizes, so hovering any of them is reliable regardless
                    of mouse path. The active group's children render in a
                    separate right-hand panel instead of inline below the
                    header — an inline accordion here previously pushed
                    every group below the expanded one further down the
                    page as its children appeared, so a mouse moving in a
                    straight line toward a lower group would have the
                    target shift out from under it mid-move before the
                    hover could register. */}
                {item.groups && openDropdown === idx && (
                  <div style={{
                    position: 'absolute',
                    top: '100%',
                    left: '0',
                    display: 'flex',
                    alignItems: 'flex-start',
                    backgroundColor: '#f8f9fa',
                    border: '1px solid #dadce0',
                    borderRadius: '8px',
                    overflow: 'hidden',
                    boxShadow: '0 1px 3px rgba(60,64,67,.3), 0 4px 8px 3px rgba(60,64,67,.15)'
                  }}
                  >
                    {/* Left: fixed list of group headers */}
                    <div style={{
                      minWidth: '230px',
                      borderRight: '1px solid #e8eaed',
                      overflowY: 'auto',
                      maxHeight: 'calc(100vh - 100px)',
                    }}>
                      {item.groups.map((group, gIdx) => {
                        const isActive = expandedGroup === gIdx;
                        return (
                          <div key={gIdx}
                            onMouseEnter={() => setExpandedGroup(gIdx)}
                            style={{
                              padding: '13px 18px',
                              fontSize: '9.5pt',
                              fontWeight: 700,
                              color: isActive ? '#1a73e8' : '#5f6368',
                              textTransform: 'uppercase',
                              letterSpacing: '0.04em',
                              backgroundColor: isActive ? '#e8f0fe' : 'transparent',
                              borderBottom: '1px solid #e8eaed',
                              cursor: 'pointer',
                              display: 'flex',
                              alignItems: 'center',
                              justifyContent: 'space-between',
                              transition: 'background-color 0.15s ease, color 0.15s ease',
                            }}
                          >
                            <span>{group.groupLabel}</span>
                            <svg
                              width="11" height="11" viewBox="0 0 24 24" fill="none"
                              stroke="currentColor" strokeWidth="3"
                              style={{ flexShrink: 0 }}
                            >
                              <polyline points="9 6 15 12 9 18"></polyline>
                            </svg>
                          </div>
                        );
                      })}
                    </div>

                    {/* Right: children of whichever group is active */}
                    <div style={{
                      minWidth: '300px',
                      overflowY: 'auto',
                      maxHeight: 'calc(100vh - 100px)',
                    }}>
                      {(item.groups[expandedGroup] || item.groups[0]).children.map((subitem, subidx, arr) => {
                        const isLast = subidx === arr.length - 1;
                        return (
                          <Link key={subidx} href={subitem.link} style={{ textDecoration: 'none' }}>
                            <div style={{
                              padding: '13px 18px',
                              borderBottom: isLast ? 'none' : '1px solid #e8eaed',
                              color: '#202124',
                              cursor: 'pointer',
                              display: 'flex',
                              alignItems: 'center',
                              gap: '10px',
                              fontSize: '12pt',
                              transition: 'all 0.2s ease'
                            }}
                            onMouseEnter={(e) => {
                              e.currentTarget.style.backgroundColor = 'rgba(26, 115, 232, 0.1)';
                              e.currentTarget.style.color = '#1a73e8';
                              e.currentTarget.style.paddingLeft = '22px';
                            }}
                            onMouseLeave={(e) => {
                              e.currentTarget.style.backgroundColor = 'transparent';
                              e.currentTarget.style.color = '#202124';
                              e.currentTarget.style.paddingLeft = '18px';
                            }}
                            >
                              <span style={{ fontSize: '14px' }}>{subitem.icon}</span>
                              {subitem.label}
                            </div>
                          </Link>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>
            );})}
          </div>

          {user?.role === 'admin' && <AdminNotifications />}

          {/* Account menu */}
          <div
            style={{ position: 'relative', marginLeft: user?.role === 'admin' ? '4px' : 'auto' }}
            onMouseEnter={() => setOpenDropdown('account')}
            onMouseLeave={() => setOpenDropdown(null)}
          >
            {user ? (
              <>
                <div style={{
                  cursor: 'pointer',
                  padding: '8px 12px',
                  borderRadius: '6px',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '6px',
                  color: openDropdown === 'account' ? '#1a73e8' : '#202124',
                  backgroundColor: openDropdown === 'account' ? 'rgba(26, 115, 232, 0.08)' : 'transparent',
                }}>
                  <span>👤</span>
                  <span title={user.name || user.email} style={{
                    fontSize: '12pt', fontWeight: '600', whiteSpace: 'nowrap',
                    overflow: 'hidden', textOverflow: 'ellipsis', maxWidth: '170px',
                  }}>{user.name || user.email}</span>
                  {user.role && (
                    <span style={{
                      fontSize: '8.5pt', fontWeight: 700, textTransform: 'uppercase',
                      padding: '2px 6px', borderRadius: '10px',
                      backgroundColor: user.role === 'admin' ? '#fce8e6' : '#e6f4ea',
                      color: user.role === 'admin' ? '#c5221f' : '#188038',
                    }}>
                      {user.role}
                    </span>
                  )}
                </div>
                {openDropdown === 'account' && (
                  <div style={{
                    position: 'absolute', top: '100%', right: 0,
                    backgroundColor: '#f8f9fa', border: '1px solid #dadce0', borderRadius: '8px',
                    overflow: 'hidden', minWidth: '200px', zIndex: 10,
                    boxShadow: '0 1px 3px rgba(60,64,67,.3), 0 4px 8px 3px rgba(60,64,67,.15)',
                  }}>
                    <Link href="/profile" style={{ textDecoration: 'none' }}>
                      <div style={{ padding: '12px 18px', color: '#202124', fontSize: '12pt', borderBottom: '1px solid #e8eaed' }}>
                        👤 My Profile
                      </div>
                    </Link>
                    {user.role === 'admin' && (
                      <>
                        <Link href="/admin/users" style={{ textDecoration: 'none' }}>
                          <div style={{ padding: '12px 18px', color: '#202124', fontSize: '12pt', borderBottom: '1px solid #e8eaed' }}>
                            🛠️ Manage Users
                          </div>
                        </Link>
                        <Link href="/admin/allowed-emails" style={{ textDecoration: 'none' }}>
                          <div style={{ padding: '12px 18px', color: '#202124', fontSize: '12pt', borderBottom: '1px solid #e8eaed' }}>
                            ✉️ Allowed Emails
                          </div>
                        </Link>
                        <Link href="/admin/api-keys" style={{ textDecoration: 'none' }}>
                          <div style={{ padding: '12px 18px', color: '#202124', fontSize: '12pt', borderBottom: '1px solid #e8eaed' }}>
                            🔑 API Keys
                          </div>
                        </Link>
                        <Link href="/admin/activity-log" style={{ textDecoration: 'none' }}>
                          <div style={{ padding: '12px 18px', color: '#202124', fontSize: '12pt', borderBottom: '1px solid #e8eaed' }}>
                            📜 Activity Log
                          </div>
                        </Link>
                        <Link href="/admin/backup" style={{ textDecoration: 'none' }}>
                          <div style={{ padding: '12px 18px', color: '#202124', fontSize: '12pt', borderBottom: '1px solid #e8eaed' }}>
                            💾 Backup & Restore
                          </div>
                        </Link>
                        <Link href="/admin/site-visits" style={{ textDecoration: 'none' }}>
                          <div style={{ padding: '12px 18px', color: '#202124', fontSize: '12pt', borderBottom: '1px solid #e8eaed' }}>
                            🌐 Site Visits
                          </div>
                        </Link>
                      </>
                    )}
                    <div
                      onClick={handleLogout}
                      style={{ padding: '12px 18px', color: '#c5221f', fontSize: '12pt', cursor: 'pointer' }}
                    >
                      🚪 Log Out
                    </div>
                  </div>
                )}
              </>
            ) : (
              <div style={{ display: 'flex', gap: '8px', alignItems: 'center', whiteSpace: 'nowrap' }}>
                <Link href="/login" style={{ textDecoration: 'none' }}>
                  <div style={{ padding: '8px 12px', fontSize: '12pt', fontWeight: 600, color: '#1a73e8', cursor: 'pointer' }}>
                    Log In
                  </div>
                </Link>
                <Link href="/register" style={{ textDecoration: 'none' }}>
                  <div className="btn btn-primary" style={{ margin: 0, padding: '8px 14px', fontSize: '11pt' }}>
                    Register
                  </div>
                </Link>
              </div>
            )}
          </div>

          {/* Status badge */}
          <div className="nav-status" style={{
            padding: '6px 14px',
            backgroundColor: '#f8f9fa',
            border: '1px solid #dadce0',
            borderRadius: '20px',
            fontSize: '10.5pt',
            color: '#188038',
            fontWeight: '600',
            display: 'flex',
            alignItems: 'center',
            gap: '6px'
          }}>
            <div style={{
              width: '6px',
              height: '6px',
              backgroundColor: '#188038',
              borderRadius: '50%',
              animation: 'pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite'
            }} />
            Active
          </div>
        </div>
      </div>

      <style>{`
        /* The badge is decoration; a narrow window needs its width for the menu. */
        @media (max-width: 1500px) { .nav-status { display: none !important; } }
        @keyframes pulse {
          0%, 100% {
            opacity: 1;
          }
          50% {
            opacity: 0.5;
          }
        }
      `}</style>
    </nav>
  );
}

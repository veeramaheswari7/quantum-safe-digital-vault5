
import { useEffect } from "react"

function BrandLogo({ compact = false }) {
  return (
    <div className="flex items-center gap-3">
      <div className="logo-orbit">
        <svg
          viewBox="0 0 100 100"
          className={compact ? "w-10 h-10" : "w-14 h-14"}
          fill="none"
          aria-hidden="true"
        >
          <defs>
            <linearGradient id="shieldGradient" x1="15" y1="10" x2="85" y2="90">
              <stop stopColor="#A78BFA" />
              <stop offset="1" stopColor="#38BDF8" />
            </linearGradient>
          </defs>
          <ellipse
            cx="50"
            cy="50"
            rx="46"
            ry="22"
            stroke="#A78BFA"
            strokeWidth="2.5"
            transform="rotate(-35 50 50)"
            opacity=".8"
          />
          <path
            d="M50 12 80 24v24c0 20-12 32-30 42C32 80 20 68 20 48V24L50 12Z"
            stroke="url(#shieldGradient)"
            strokeWidth="4"
            fill="#15152D"
          />
          <rect
            x="37"
            y="43"
            width="26"
            height="22"
            rx="5"
            stroke="#E9D5FF"
            strokeWidth="3"
          />
          <path
            d="M42 43v-7a8 8 0 0 1 16 0v7"
            stroke="#E9D5FF"
            strokeWidth="3"
            strokeLinecap="round"
          />
          <circle cx="50" cy="53" r="2.5" fill="#E9D5FF" />
          <path d="M50 55v4" stroke="#E9D5FF" strokeWidth="2" />
          <circle cx="88" cy="18" r="4" fill="#C4B5FD" />
        </svg>
      </div>

      <div>
        <p className="text-xl font-extrabold tracking-[0.12em] text-white md:text-2xl">
          DHARVIKAJ
        </p>
        {!compact && (
          <p className="text-[9px] tracking-[0.18em] text-violet-300 md:text-[10px]">
            QUANTUM-SAFE DIGITAL VAULT
          </p>
        )}
      </div>
    </div>
  )
}

const features = [
  {
    icon: "⚛",
    title: "Quantum-Safe Encryption",
    description:
      "Post-quantum key encapsulation combined with authenticated encryption.",
  },
  {
    icon: "🛡️",
    title: "Secure Authentication",
    description:
      "Protected account access and secure recovery workflows.",
  },
  {
    icon: "☁",
    title: "Encrypted Cloud Storage",
    description:
      "Keep important digital documents protected and organized.",
  },
  {
    icon: "⚡",
    title: "Instant & Reliable Access",
    description:
      "Access and manage your documents through a simple dashboard.",
  },
]

const technologies = [
  ["ML-KEM-768", "Key Encapsulation"],
  ["ML-DSA-65", "Digital Signatures"],
  ["AES-256-GCM", "Data Encryption"],
  ["HKDF-SHA256", "Key Derivation"],
]

const securityLayers = [
  ["01", "Key Encapsulation", "ML-KEM-768 establishes a shared secret."],
  ["02", "Key Derivation", "HKDF-SHA256 derives encryption key material."],
  [
    "03",
    "Authenticated Encryption",
    "AES-256-GCM protects document confidentiality and integrity.",
  ],
  [
    "04",
    "Digital Signatures",
    "ML-DSA-65 supports digital signature verification.",
  ],
]

export default function Home({ onLogin, onGetStarted, onSignup }) {
  useEffect(() => {
    const elements = document.querySelectorAll(".reveal")

    if (!("IntersectionObserver" in window)) {
      elements.forEach((element) => element.classList.add("visible"))
      return
    }

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("visible")
            observer.unobserve(entry.target)
          }
        })
      },
      { threshold: 0.12 }
    )

    elements.forEach((element) => observer.observe(element))

    return () => observer.disconnect()
  }, [])

  const handleContact = () => {
    window.location.href = "mailto:contact@dharvikaj.com"
  }

  const handleGetStarted = () => {
    if (onGetStarted) {
      onGetStarted()
    } else if (onSignup) {
      onSignup()
    }
  }

  const handleSignup = () => {
    if (onSignup) {
      onSignup()
    }
  }

  return (
    <div className="min-h-screen overflow-hidden bg-[#080B18] text-white">
      <style>{`
        @keyframes float {
          0%, 100% { transform: translateY(0); }
          50% { transform: translateY(-15px); }
        }

        @keyframes orbit {
          from { transform: rotate(0deg); }
          to { transform: rotate(360deg); }
        }

        @keyframes reverseOrbit {
          from { transform: rotate(360deg); }
          to { transform: rotate(0deg); }
        }

        @keyframes pulseGlow {
          0%, 100% { opacity: .45; transform: scale(.95); }
          50% { opacity: .9; transform: scale(1.08); }
        }

        @keyframes entrance {
          from { opacity: 0; transform: translateY(28px); }
          to { opacity: 1; transform: translateY(0); }
        }

        .hero-entrance {
          opacity: 0;
          animation: entrance .9s ease forwards;
        }

        .delay-1 { animation-delay: .15s; }
        .delay-2 { animation-delay: .3s; }
        .delay-3 { animation-delay: .45s; }

        .floating {
          animation: float 5s ease-in-out infinite;
        }

        .orbit-ring {
          animation: orbit 18s linear infinite;
          transform-origin: center;
        }

        .reverse-orbit {
          animation: reverseOrbit 24s linear infinite;
          transform-origin: center;
        }

        .glow-pulse {
          animation: pulseGlow 4s ease-in-out infinite;
        }

        .logo-orbit {
          animation: float 4s ease-in-out infinite;
        }

        .reveal {
          opacity: 0;
          transform: translateY(35px);
          transition: opacity .8s ease, transform .8s ease;
        }

        .reveal.visible {
          opacity: 1;
          transform: translateY(0);
        }

        .feature-card {
          transition: transform .35s ease, border-color .35s ease, box-shadow .35s ease;
        }

        .feature-card:hover {
          transform: translateY(-10px);
          border-color: rgba(167,139,250,.65);
          box-shadow: 0 15px 45px rgba(109,40,217,.16);
        }

        .feature-card:hover .feature-icon {
          transform: scale(1.2) rotate(8deg);
        }

        .feature-icon {
          transition: transform .35s ease;
        }

        .tech-card {
          transition: all .3s ease;
        }

        .tech-card:hover {
          transform: translateY(-5px);
          border-color: rgba(139,92,246,.7);
          background: rgba(139,92,246,.12);
        }

        .gradient-button {
          background-size: 200% auto;
          transition: all .35s ease;
        }

        .gradient-button:hover {
          background-position: right center;
          transform: translateY(-3px);
          box-shadow: 0 12px 35px rgba(124,58,237,.3);
        }

        .nav-link {
          position: relative;
        }

        .nav-link::after {
          content: "";
          position: absolute;
          width: 0;
          height: 2px;
          left: 0;
          bottom: -7px;
          background: #A78BFA;
          transition: width .3s ease;
        }

        .nav-link:hover::after {
          width: 100%;
        }

        @media (prefers-reduced-motion: reduce) {
          *, *::before, *::after {
            animation-duration: .01ms !important;
            animation-iteration-count: 1 !important;
            transition-duration: .01ms !important;
            scroll-behavior: auto !important;
          }

          .reveal {
            opacity: 1;
            transform: none;
          }
        }
      `}</style>

      {/* BACKGROUND EFFECTS */}
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute -left-40 top-20 h-96 w-96 rounded-full bg-violet-600/10 blur-[130px] glow-pulse" />
        <div className="absolute -right-40 top-1/3 h-96 w-96 rounded-full bg-cyan-500/10 blur-[130px] glow-pulse" />
        <div className="absolute bottom-0 left-1/3 h-80 w-80 rounded-full bg-purple-600/10 blur-[120px]" />
      </div>

      {/* NAVIGATION */}
      <nav className="sticky top-0 z-40 border-b border-white/10 bg-[#080B18]/85 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 py-4 md:px-8">
          <a href="#home" aria-label="DHARVIKAJ home">
            <BrandLogo compact />
          </a>

          <div className="hidden items-center gap-7 text-sm text-slate-300 lg:flex">
            {["Home", "About", "Features", "Security", "Contact"].map(
              (item) => (
                <a
                  key={item}
                  href={`#${item.toLowerCase()}`}
                  className="nav-link transition hover:text-violet-300"
                >
                  {item}
                </a>
              )
            )}
          </div>

          {/* LOGIN AND SIGNUP */}
          <div className="flex shrink-0 items-center gap-2 sm:gap-3">
            <button
              type="button"
              onClick={onLogin}
              className="rounded-xl border border-violet-400/60 px-3 py-2.5 text-xs font-semibold text-violet-200 transition hover:bg-violet-500/10 hover:text-white sm:px-5 sm:text-sm"
            >
              Login
            </button>

            <button
              type="button"
              onClick={handleSignup}
              className="gradient-button rounded-xl bg-gradient-to-r from-violet-600 to-blue-600 px-3 py-2.5 text-xs font-bold text-white sm:px-5 sm:text-sm"
            >
              Sign Up →
            </button>
          </div>
        </div>
      </nav>

      {/* HERO */}
      <section
        id="home"
        className="relative mx-auto grid max-w-7xl items-center gap-14 px-5 py-20 md:px-8 md:py-28 lg:grid-cols-2"
      >
        <div className="relative z-10">
          <div className="hero-entrance inline-flex items-center gap-2 rounded-full border border-violet-400/30 bg-violet-500/10 px-4 py-2 text-xs font-semibold tracking-wide text-violet-200">
            <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" />
            POST-QUANTUM CRYPTOGRAPHY READY
          </div>

          <div className="hero-entrance delay-1 mt-7">
            <BrandLogo />
          </div>

          <h1 className="hero-entrance delay-2 mt-9 text-4xl font-extrabold leading-tight md:text-6xl">
            Your Digital World.
            <span className="block bg-gradient-to-r from-violet-300 via-purple-400 to-cyan-300 bg-clip-text text-transparent">
              Protected for Tomorrow.
            </span>
          </h1>

          <p className="hero-entrance delay-3 mt-7 max-w-xl text-base leading-8 text-slate-400 md:text-lg">
            Secure your documents, data and identity with next-generation
            quantum-resistant encryption. Because your privacy deserves
            a future-proof shield.
          </p>

          <div className="hero-entrance delay-3 mt-9 flex flex-wrap gap-4">
            <button
              type="button"
              onClick={handleGetStarted}
              className="gradient-button rounded-xl bg-gradient-to-r from-violet-600 via-purple-600 to-blue-600 px-7 py-3.5 font-bold shadow-lg shadow-violet-900/30"
            >
              Get Started →
            </button>

            <a
              href="#features"
              className="rounded-xl border border-slate-600 px-7 py-3.5 font-semibold text-slate-200 transition hover:border-violet-400 hover:bg-violet-500/10 hover:text-violet-200"
            >
              Learn More
            </a>
          </div>

          <p className="hero-entrance delay-3 mt-10 text-sm font-semibold tracking-widest text-violet-300">
            TRUST BEYOND TOMORROW.
          </p>
        </div>

        {/* ANIMATED SHIELD */}
        <div className="relative mx-auto flex w-full max-w-lg items-center justify-center reveal">
          <div className="absolute h-80 w-80 rounded-full bg-violet-600/20 blur-[100px] glow-pulse" />

          <div className="floating relative w-full rounded-[2rem] border border-violet-400/20 bg-gradient-to-br from-[#17152D] via-[#11182B] to-[#0C1425] p-8 shadow-2xl shadow-violet-950/40 md:p-12">
            <div className="absolute inset-3 rounded-[1.5rem] border border-white/5" />

            <div className="relative flex justify-center py-8">
              <svg
                viewBox="0 0 240 240"
                className="w-64 max-w-full overflow-visible"
                fill="none"
                role="img"
                aria-label="DHARVIKAJ shield and lock emblem"
              >
                <defs>
                  <linearGradient
                    id="heroShield"
                    x1="35"
                    y1="20"
                    x2="200"
                    y2="220"
                  >
                    <stop stopColor="#C4B5FD" />
                    <stop offset=".5" stopColor="#8B5CF6" />
                    <stop offset="1" stopColor="#38BDF8" />
                  </linearGradient>
                  <filter id="glow">
                    <feGaussianBlur stdDeviation="5" result="blur" />
                    <feMerge>
                      <feMergeNode in="blur" />
                      <feMergeNode in="SourceGraphic" />
                    </feMerge>
                  </filter>
                </defs>

                <g className="orbit-ring">
                  <ellipse
                    cx="120"
                    cy="120"
                    rx="108"
                    ry="49"
                    stroke="#A78BFA"
                    strokeWidth="2"
                    opacity=".8"
                  />
                  <circle cx="228" cy="120" r="5" fill="#C4B5FD" />
                </g>

                <g className="reverse-orbit">
                  <ellipse
                    cx="120"
                    cy="120"
                    rx="108"
                    ry="49"
                    stroke="#38BDF8"
                    strokeWidth="1.5"
                    opacity=".5"
                  />
                  <circle cx="12" cy="120" r="4" fill="#38BDF8" />
                </g>

                <path
                  d="M120 22 190 49v57c0 52-29 86-70 111-41-25-70-59-70-111V49l70-27Z"
                  fill="#17152D"
                  stroke="url(#heroShield)"
                  strokeWidth="5"
                  filter="url(#glow)"
                />

                <path
                  d="M120 38 176 59v47c0 42-22 69-56 91-34-22-56-49-56-91V59l56-21Z"
                  stroke="#C4B5FD"
                  strokeWidth="1.5"
                  opacity=".45"
                />

                <rect
                  x="86"
                  y="103"
                  width="68"
                  height="57"
                  rx="11"
                  stroke="#E9D5FF"
                  strokeWidth="5"
                />
                <path
                  d="M98 103V85a22 22 0 0 1 44 0v18"
                  stroke="#E9D5FF"
                  strokeWidth="5"
                  strokeLinecap="round"
                />
                <circle cx="120" cy="128" r="7" fill="#C4B5FD" />
                <path
                  d="M120 135v10"
                  stroke="#C4B5FD"
                  strokeWidth="5"
                  strokeLinecap="round"
                />
              </svg>
            </div>

            <h2 className="relative text-center text-2xl font-bold">
              Quantum-Safe Protection
            </h2>

            <p className="relative mx-auto mt-3 max-w-sm text-center text-sm leading-6 text-slate-400">
              Designed to protect digital documents against emerging
              quantum computing threats.
            </p>

            <div className="relative mt-8 grid grid-cols-2 gap-3">
              {technologies.map(([name, detail]) => (
                <div
                  key={name}
                  className="tech-card rounded-xl border border-white/5 bg-white/[0.04] p-4"
                >
                  <p className="text-sm font-bold text-violet-300">{name}</p>
                  <p className="mt-2 text-xs text-slate-400">{detail}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* FEATURES */}
      <section
        id="features"
        className="border-y border-white/5 bg-[#101426] px-5 py-20 md:px-8"
      >
        <div className="mx-auto max-w-7xl">
          <div className="reveal mx-auto max-w-2xl text-center">
            <p className="text-sm font-bold tracking-[0.2em] text-violet-300">
              WHY DHARVIKAJ
            </p>
            <h2 className="mt-4 text-3xl font-bold md:text-4xl">
              Security for a New Digital Era
            </h2>
            <p className="mt-4 leading-7 text-slate-400">
              One secure place to protect and manage your digital identity
              and documents.
            </p>
          </div>

          <div className="mt-12 grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
            {features.map((feature, index) => (
              <div
                key={feature.title}
                className="feature-card reveal rounded-2xl border border-slate-700/70 bg-[#151C30] p-6"
                style={{ transitionDelay: `${index * 100}ms` }}
              >
                <div className="feature-icon text-4xl">{feature.icon}</div>
                <h3 className="mt-5 text-lg font-bold">{feature.title}</h3>
                <p className="mt-3 text-sm leading-6 text-slate-400">
                  {feature.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* SECURITY */}
      <section id="security" className="px-5 py-24 md:px-8">
        <div className="reveal mx-auto max-w-5xl text-center">
          <p className="text-sm font-bold tracking-[0.2em] text-violet-300">
            BUILT FOR TOMORROW
          </p>
          <h2 className="mt-4 text-3xl font-bold md:text-4xl">
            Security Built for the Future
          </h2>
          <p className="mx-auto mt-6 max-w-3xl leading-8 text-slate-400">
            DHARVIKAJ combines post-quantum key encapsulation, authenticated
            encryption, secure key derivation and digital signatures to
            provide multiple layers of document protection.
          </p>

          <div className="mt-12 grid gap-4 text-left sm:grid-cols-2">
            {securityLayers.map(([number, title, description], index) => (
              <div
                key={number}
                className="reveal rounded-2xl border border-violet-400/15 bg-[#11182B] p-6 transition hover:border-violet-400/50"
                style={{ transitionDelay: `${index * 100}ms` }}
              >
                <span className="text-sm font-bold tracking-widest text-violet-400">
                  {number}
                </span>
                <h3 className="mt-3 text-lg font-bold">{title}</h3>
                <p className="mt-2 text-sm leading-6 text-slate-400">
                  {description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ABOUT */}
      <section
        id="about"
        className="border-y border-white/5 bg-[#101426] px-5 py-24 text-center md:px-8"
      >
        <div className="reveal mx-auto max-w-3xl">
          <div className="mb-7 flex justify-center">
            <BrandLogo />
          </div>
          <h2 className="text-3xl font-bold md:text-4xl">
            About DHARVIKAJ
          </h2>
          <p className="mt-6 leading-8 text-slate-400">
            DHARVIKAJ is a quantum-safe digital document vault designed to
            help people securely store, manage and access important digital
            documents using modern cryptographic technologies.
          </p>
          <button
            type="button"
            onClick={handleGetStarted}
            className="gradient-button mt-8 rounded-xl bg-gradient-to-r from-violet-600 to-blue-600 px-7 py-3 font-bold"
          >
            Get Started →
          </button>
        </div>
      </section>

      {/* CONTACT AND FOOTER */}
      <footer id="contact" className="px-5 py-14 md:px-8">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-8 border-b border-white/10 pb-9 text-center md:flex-row md:text-left">
          <div>
            <BrandLogo compact />
            <p className="mt-3 text-xs tracking-widest text-violet-300">
              TRUST BEYOND TOMORROW.
            </p>
          </div>

          <div>
            <p className="font-semibold">Contact</p>
            <p className="mt-2 text-sm text-slate-400">
              For project enquiries and support
            </p>
            <button
              type="button"
              onClick={handleContact}
              className="mt-2 text-sm text-violet-300 transition hover:text-cyan-300"
            >
              Contact us →
            </button>
          </div>
        </div>

        <p className="mx-auto mt-7 max-w-7xl text-center text-xs text-slate-500">
          © 2026 DHARVIKAJ · Quantum-Safe Digital Vault. All rights reserved.
        </p>
      </footer>
    </div>
  )
}

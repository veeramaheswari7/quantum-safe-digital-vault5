# 🔐 Quantum-Safe Digital Vault

### A Secure Digital Document Storage System Using Post-Quantum Cryptography

![Python](https://img.shields.io/badge/Python-3.13-blue)
![React](https://img.shields.io/badge/React-Vite-61DAFB)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688)
![Cryptography](https://img.shields.io/badge/Security-Post--Quantum-purple)
![Status](https://img.shields.io/badge/Project-Under%20Development-orange)

## 📌 1. Project Overview

The **Quantum-Safe Digital Vault** is a secure digital document storage application designed to protect sensitive documents against both classical and future quantum-computing-based cyber threats.

Traditional cryptographic algorithms may become vulnerable when sufficiently powerful quantum computers become available. This project explores Post-Quantum Cryptography (PQC) to improve long-term document security.

The application combines post-quantum key encapsulation, digital signatures, symmetric encryption, and secure key derivation to provide a protected environment for storing and accessing digital documents.

## 🎯 2. Problem Statement

Digital document storage platforms rely heavily on cryptographic techniques to protect confidential information.

However, the development of quantum computers introduces potential threats to widely used public-key cryptographic algorithms, particularly RSA and Elliptic Curve Cryptography (ECC).

An attacker could potentially collect encrypted information today and attempt to decrypt it in the future using a sufficiently capable quantum computer. This is commonly known as the **Harvest Now, Decrypt Later** threat.

Therefore, there is a need for a document storage system that explores quantum-resistant cryptographic algorithms to provide stronger protection for sensitive digital information.

## 💡 3. Project Objectives

- Develop a secure digital document storage platform.
- Integrate Post-Quantum Cryptography algorithms.
- Protect documents using AES-256-GCM encryption.
- Implement ML-KEM for quantum-resistant key encapsulation.
- Implement ML-DSA for digital document signatures.
- Use HKDF for secure cryptographic key derivation.
- Implement secure user authentication and account recovery.
- Support document upload, download, and management.
- Explore secure key rotation and migration mechanisms.

## 🛡️ 4. Security Technologies

### 4.1 Classical Cryptography

Classical cryptography uses mathematical problems that are considered difficult for conventional computers to solve.

Examples include:
- RSA
- ECC
- AES
- SHA-256

Some widely used public-key cryptographic algorithms, including RSA and ECC, are vulnerable to sufficiently powerful quantum computers running Shor's algorithm.

### 4.2 Post-Quantum Cryptography

Post-Quantum Cryptography uses mathematical problems designed to resist attacks from both classical and quantum computers.

This project incorporates the following NIST-standardized algorithms:

**ML-KEM-768 (FIPS 203)**

- Used for secure key encapsulation.
- Enables two parties to establish a shared secret.
- Based on module-lattice cryptography.

**ML-DSA-65 (FIPS 204)**

- Used for digital signatures.
- Provides document authenticity and integrity verification.
- Based on module-lattice cryptography.

### 4.3 AES-256-GCM

AES-256-GCM is used for document encryption.

It provides:
- Confidentiality.
- Authentication.
- Integrity protection.

### 4.4 HKDF-SHA256

HKDF (HMAC-based Key Derivation Function) derives cryptographic keys from existing secret material.

It is used in the project to derive encryption keys securely.

## 🏗️ 5. System Architecture

The application follows a frontend-backend architecture.

```text
              USER
                |
                v
       REACT FRONTEND
                |
                v
          FASTAPI BACKEND
                |
        +-------+-------+
        |               |
        v               v
   AUTHENTICATION   DOCUMENT API
        |               |
        v               v
     JWT TOKENS    HYBRID ENCRYPTION
                        |
             +----------+----------+
             |                     |
             v                     v
          ML-KEM-768           AES-256-GCM
             |                     |
             +----------+----------+
                        |
                        v
                 ENCRYPTED STORAGE
                        |
                        v
                   MONGODB

             ML-DSA-65
                  |
                  v
          DIGITAL SIGNATURES
```

## ⚙️ 6. Technologies Used

| Component | Technology |
|---|---|
| Frontend | React.js |
| Frontend tooling | Vite |
| Styling | Tailwind CSS |
| Backend | Python, FastAPI |
| Database | MongoDB Atlas |
| Database driver | PyMongo |
| Authentication | JWT |
| Password hashing | Argon2 |
| Key encapsulation | ML-KEM-768 |
| Digital signatures | ML-DSA-65 |
| Document encryption | AES-256-GCM |
| Key derivation | HKDF-SHA256 |
| Cryptographic library | Python cryptography |
| Testing | Pytest |
| Version control | Git and GitHub |

## ✨ 7. Implemented Features

### User Authentication
- User registration.
- User login.
- JWT-based authentication.
- Argon2 password hashing.

### Secure Document Management
- Document upload.
- Encrypted document storage.
- Document download.
- Document listing.
- Document trash management.

### Hybrid Post-Quantum Encryption
- ML-KEM-768 key encapsulation.
- Shared secret generation.
- HKDF-SHA256 key derivation.
- AES-256-GCM document encryption.

### Digital Signatures
- ML-DSA-65 key generation.
- Document signing.
- Digital signature verification.
- Document integrity verification during download.

### Key Management
- User-specific cryptographic key pairs.
- Password-protected private keys.
- Vault recovery codes.
- Versioned encryption keys.
- Key migration and rotation support.

### Account Recovery
- Account recovery code generation.
- Secure recovery code hashing.
- Password reset using recovery codes.
- Recovery code rotation.
- Five-attempt lockout with a 15-minute lock period.
- JWT session invalidation after password reset.

## 📂 8. Project Structure

```text
quantum-safe-digital-vault/
│
├── frontend/
│   └── src/
│       ├── App.jsx
│       ├── login.jsx
│       ├── App.css
│       ├── index.css
│       └── main.jsx
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── auth.py
│   │   │   ├── documents.py
│   │   │   ├── users.py
│   │   │   └── security.py
│   │   │
│   │   ├── database/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── middleware/
│   │   └── main.py
│   │
│   ├── test_account_recovery.py
│   ├── requirements.txt
│   └── requirements-dev.txt
│
├── vault_crypto/
│   ├── post_quantum/
│   │   ├── ml_kem.py
│   │   └── ml_dsa.py
│   │
│   └── hybrid/
│       └── hybrid_encryption.py
│
├── storage/
├── database/
├── tests/
├── docs/
├── docker-compose.yml
├── .gitignore
└── README.md
```

## 🚀 9. Installation and Setup

### Prerequisites

Install the following:

- Python 3.13+
- Node.js and npm
- Git
- MongoDB Atlas account

### Step 1: Clone the Repository

```bash
git clone https://github.com/veeramaheswari7/quantum-safe-digital-vault5.git

cd quantum-safe-digital-vault5
```

### Step 2: Start the Backend

```bash
cd backend

python -m venv .venv
```

Activate the virtual environment on Windows:

```bash
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

Configure the backend `.env` file with the required MongoDB connection and cryptographic secrets.

Start the backend:

```bash
uvicorn app.main:app --reload
```

Backend URL:

`http://127.0.0.1:8000`

API documentation:

`http://127.0.0.1:8000/docs`

### Step 3: Start the Frontend

Open another terminal:

```bash
cd frontend

npm install

npm run dev
```

Frontend URL:

`http://localhost:5173`

## 🧪 10. Testing

The backend uses Pytest for automated testing.

Run the test suite:

```bash
cd backend

pytest -q
```

The current recorded test result is:

**42 tests passed.**

The tests cover cryptographic operations, authentication, key management, document encryption, signatures, and account recovery.

## 🔮 11. Future Enhancements

- Complete frontend account recovery interface.
- Additional security testing and penetration testing.
- Enhanced audit logging and monitoring.
- Secure key rotation across historical document versions.
- Improved deployment and production infrastructure.
- Additional integration and real-world security testing.

## 🔐 12. Security Considerations

This project is an academic and development-oriented implementation of quantum-safe document storage.

Although it incorporates standardized post-quantum algorithms, this does not automatically guarantee complete protection against every attack.

Production deployment requires additional security reviews, infrastructure hardening, key backup and recovery planning, rate limiting, and independent cryptographic assessment.

Never commit `.env` files, private keys, passwords, or recovery codes to GitHub.

## 📚 13. References

- [NIST Post-Quantum Cryptography](https://csrc.nist.gov/projects/post-quantum-cryptography)
- [FIPS 203 – Module-Lattice-Based Key-Encapsulation Mechanism Standard](https://csrc.nist.gov/pubs/fips/203/final)
- [FIPS 204 – Module-Lattice-Based Digital Signature Standard](https://csrc.nist.gov/pubs/fips/204/final)
- [Python Cryptography Documentation](https://cryptography.io/)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [React Documentation](https://react.dev/)

## 👩‍💻 14. Project Information

**Project Name:** Quantum-Safe Digital Vault

**Category:** Cybersecurity / Post-Quantum Cryptography / Secure Document Storage

**Repository:** [GitHub – Quantum-Safe Digital Vault](https://github.com/veeramaheswari7/quantum-safe-digital-vault5)

---

*Building a more secure digital future with Post-Quantum Cryptography.* 🔐
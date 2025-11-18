# Backend Replication Agent

**Automatically generate complete backend systems from HAR (HTTP Archive) files**

## 📌 What is This?

The Backend Replication Agent is an intelligent system that analyzes web applications by examining their network traffic (HAR files) and automatically generates a complete, production-ready FastAPI backend that replicates the observed behavior.

**Simply put:** Give it a HAR file → Get a complete backend with API, database, tests, and documentation!

---

## 🎯 What It Generates

From a single HAR file, the agent creates:

- ✅ **Complete FastAPI Backend** - All endpoints, routers, and handlers
- ✅ **Database Schema** - PostgreSQL schema with tables and relationships
- ✅ **SQLAlchemy Models** - ORM models for database access
- ✅ **Pydantic Schemas** - Request/response validation models
- ✅ **OpenAPI Documentation** - Interactive API docs
- ✅ **Comprehensive Tests** - Full test suite with edge cases
- ✅ **Docker Setup** - Ready-to-deploy containers
- ✅ **Migrations** - Database migration files

---

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- HAR file from target application

### Installation & Setup

```bash
# 1. Navigate to project directory
cd backend-replication-agent

# 2. Create virtual environment
python3 -m venv venv

# 3. Activate virtual environment
source venv/bin/activate

# 4. Install dependencies
pip install click loguru rich pyyaml
```

### Basic Usage

```bash
# Run the agent with your HAR file
./run_agent.sh --har samples/your-app.har --output my_backend
```

That's it! Your complete backend is now in the `my_backend/` directory.

---

## 📖 Step-by-Step Guide

### Step 1: Capture HAR File from Target Application

#### Using Chrome DevTools:

1. **Open your target application** in Chrome (e.g., Asana, GitHub, your company app)
2. **Open DevTools** (Press F12)
3. **Go to Network tab**
4. **Check "Preserve log"** checkbox
5. **Navigate through the application:**
   - Visit all pages you want to replicate
   - Perform CRUD operations (Create, Read, Update, Delete)
   - Use all features you want in your backend
6. **Right-click in Network tab** → Select **"Save all as HAR with content"**
7. **Save file** to `samples/` directory

#### Important Tips:

- ✅ Capture comprehensive usage (more actions = better inference)
- ✅ Include create, read, update, delete operations
- ✅ Navigate through different sections
- ⚠️ Remove sensitive data (tokens, passwords) before using

### Step 2: Run the Agent

```bash
# Basic usage
./run_agent.sh --har samples/your-app.har --output your_backend

# With verbose logging (see detailed progress)
./run_agent.sh --har samples/your-app.har --output your_backend --verbose
```

**What happens:**
1. Parses HAR file (extracts API calls)
2. Infers API structure (endpoints, methods, parameters)
3. Infers database schema (tables, relationships)
4. Detects business logic (validation rules, patterns)
5. Generates FastAPI backend code
6. Creates OpenAPI documentation
7. Generates database schema
8. Creates comprehensive tests

### Step 3: Review Generated Code

```bash
# Navigate to generated backend
cd your_backend

# View structure
ls -la

# Check main application
cat app/main.py

# Check database schema
cat schema.sql

# Check API documentation
cat api.yml
```

**Generated Structure:**
```
your_backend/
├── app/
│   ├── main.py           # FastAPI application
│   ├── config.py         # Configuration
│   ├── database.py       # Database setup
│   ├── routers/          # API endpoints
│   ├── schemas/          # Pydantic models
│   ├── models/           # SQLAlchemy models
│   ├── services/         # Business logic
│   └── validations/      # Custom validators
├── tests/                # Test suite
├── migrations/           # Database migrations
├── schema.sql            # Complete DB schema
├── api.yml               # OpenAPI spec
└── requirements.txt      # Dependencies
```

### Step 4: Install Backend Dependencies

```bash
cd your_backend

# Install required packages
pip install -r requirements.txt
```

### Step 5: Set Up Database

#### Option A: PostgreSQL (Recommended for Production)

```bash
# Create database
createdb your_app_db

# Run schema
psql your_app_db < schema.sql

# Set environment variable
export DATABASE_URL="postgresql://user:password@localhost:5432/your_app_db"
```

#### Option B: SQLite (Quick Testing)

```bash
# Modify app/database.py
# Change engine creation to:
# engine = create_engine("sqlite:///./test.db", connect_args={"check_same_thread": False})
```

### Step 6: Run the Backend

```bash
cd app

# Set Python path
export PYTHONPATH="${PYTHONPATH}:$(pwd)/.."

# Start the server
python3 -m uvicorn main:app --reload --port 8000
```

**Server will start at:** `http://localhost:8000`

### Step 7: Test the API

```bash
# In a new terminal:

# Health check
curl http://localhost:8000/health

# API documentation (open in browser)
xdg-open http://localhost:8000/docs

# Root endpoint
curl http://localhost:8000/

# Your generated endpoints
curl http://localhost:8000/api/your-resource
```

### Step 8: Run Tests

```bash
cd your_backend

# Install test dependencies
pip install pytest pytest-asyncio httpx

# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=app --cov-report=html
```

---

## 📋 Example: JSONPlaceholder Backend

An example backend generated from JSONPlaceholder API is included in `jsonplaceholder_backend/`:

### Quick Test:

```bash
# View generated code
cat jsonplaceholder_backend/app/main.py

# View database schema
cat jsonplaceholder_backend/schema.sql

# View API spec
cat jsonplaceholder_backend/api.yml

# Run it
cd jsonplaceholder_backend/app
export PYTHONPATH="${PYTHONPATH}:$(pwd)/.."
python3 -m uvicorn main:app --reload
```

### What Was Generated:

- ✅ `/api/posts` endpoint (GET)
- ✅ `posts` database table
- ✅ Complete CRUD operations
- ✅ Request/response validation
- ✅ Comprehensive test suite
- ✅ OpenAPI documentation

---

## 🐳 Docker Deployment

### Option 1: Quick Docker Setup

```bash
# Copy generated backend
cp -r your_backend generated_backend

# Navigate to docker directory
cd docker

# Start all services
docker-compose up -d

# Check logs
docker-compose logs -f app

# Access API
curl http://localhost:8000/docs
```

### Option 2: Custom Docker Setup

```bash
# Build image
docker build -t your-backend -f docker/Dockerfile .

# Run container
docker run -d -p 8000:8000 \
  -e DATABASE_URL=postgresql://user:pass@db:5432/dbname \
  your-backend
```

---

## ⚙️ Configuration

### Environment Variables

Create a `.env` file in your generated backend:

```env
# Database
DATABASE_URL=postgresql://user:password@localhost:5432/dbname

# Application
PORT=8000
DEBUG=false
LOG_LEVEL=info

# Security
SECRET_KEY=your-secret-key-here
ALLOWED_ORIGINS=http://localhost:3000,http://localhost:8000
```

### Agent Options

```bash
# Get help
./run_agent.sh --help

# Available options:
--har PATH       # Path to HAR file (required)
--output TEXT    # Output directory (default: generated_backend)
--verbose        # Enable detailed logging
```

---

## 📚 Project Structure

```
backend-replication-agent/
├── agent/                              # Core agent code
│   ├── runner.py                       # CLI orchestrator
│   ├── har_parser.py                   # HAR file parser
│   ├── api_inference.py                # API structure inference
│   ├── schema_inference.py             # Database schema inference
│   ├── business_logic_detector.py      # Business logic detection
│   └── code_generator/                 # Code generation modules
│       ├── fastapi_generator.py        # FastAPI code generator
│       ├── openapi_generator.py        # OpenAPI spec generator
│       ├── sql_schema_generator.py     # SQL schema generator
│       └── tests_generator.py          # Test suite generator
│
├── samples/                            # Sample HAR files
│   ├── README.md                       # HAR capture instructions
│   └── test_app.har                    # Example HAR file
│
├── docker/                             # Docker configuration
│   ├── Dockerfile                      # Backend container
│   └── docker-compose.yml              # Multi-container setup
│
├── jsonplaceholder_backend/            # Example generated backend
│   ├── app/                            # FastAPI application
│   ├── tests/                          # Test suite
│   ├── schema.sql                      # Database schema
│   └── api.yml                         # OpenAPI spec
│
├── run_agent.sh                        # Convenient runner script
├── requirements.txt                    # Agent dependencies
├── .env.template                       # Environment template
└── README.md                           # This file
```

---

## 🎓 How It Works

### 1. HAR Parsing
- Extracts all HTTP requests and responses
- Filters out static assets (JS, CSS, images)
- Identifies API calls by patterns and content types

### 2. API Inference
- Analyzes request/response patterns
- Infers endpoint schemas (request/response structures)
- Detects validation rules from observed data
- Identifies pagination, filtering, sorting patterns

### 3. Database Schema Inference
- Maps API responses to database tables
- Infers relationships between entities
- Generates appropriate field types and constraints
- Creates indexes for performance

### 4. Business Logic Detection
- Identifies validation rules from data patterns
- Detects conditional fields
- Recognizes state machines (status fields)
- Infers authentication requirements

### 5. Code Generation
- Generates FastAPI routes and handlers
- Creates SQLAlchemy ORM models
- Generates Pydantic validation schemas
- Creates comprehensive test suites
- Generates OpenAPI documentation

---

## 🔧 Troubleshooting

### Problem: Module not found errors

```bash
# Solution: Set PYTHONPATH
export PYTHONPATH="${PYTHONPATH}:$(pwd)"
```

### Problem: Database connection errors

```bash
# Solution 1: Use SQLite for testing
# Modify app/database.py to use SQLite

# Solution 2: Check PostgreSQL is running
sudo systemctl status postgresql

# Solution 3: Verify connection string
echo $DATABASE_URL
```

### Problem: Port already in use

```bash
# Solution 1: Use different port
uvicorn main:app --reload --port 8001

# Solution 2: Kill existing process
lsof -ti:8000 | xargs kill
```

### Problem: HAR file not parsing

```bash
# Solution: Validate HAR file
python3 -m json.tool samples/your-app.har > /dev/null

# Check if valid: should output nothing
# If errors: HAR file is malformed
```

---

## 💡 Best Practices

### Capturing High-Quality HAR Files

1. **Clear browser cache** before capturing
2. **Perform complete workflows** (create, edit, delete)
3. **Capture multiple scenarios** (empty state, full state, errors)
4. **Include all CRUD operations**
5. **Navigate through all pages** you want to replicate
6. **Remove sensitive data** before using

### Generated Backend Customization

1. **Review generated code** before deploying
2. **Add authentication** as needed
3. **Customize business logic** in `services/`
4. **Add custom validation** in `validations/`
5. **Extend models** with additional fields
6. **Configure CORS** properly for your frontend

### Security Considerations

- ⚠️ Remove authentication tokens from HAR files
- ⚠️ Generate strong `SECRET_KEY` for production
- ⚠️ Configure proper CORS origins
- ⚠️ Use environment variables for sensitive data
- ⚠️ Enable HTTPS in production
- ⚠️ Implement rate limiting

---

## 📊 Use Cases

### 1. API Replication
Clone third-party APIs or create compatible alternatives

### 2. Rapid Prototyping
Generate backend quickly from frontend mockups

### 3. Legacy System Modernization
Analyze old applications and generate modern backends

### 4. Learning & Documentation
Understand how applications work by analyzing their APIs

### 5. Testing & QA
Create test backends that mirror production behavior

---

## 🎯 Limitations & Notes

- Requires comprehensive HAR file for accurate generation
- Complex business logic may need manual refinement
- Authentication/authorization needs customization
- Some edge cases might not be captured automatically
- Works best with RESTful JSON APIs

---

## 🛠️ Advanced Usage

### Custom Output Directory

```bash
./run_agent.sh --har samples/app.har --output custom_backend_name
```

### Multiple Applications

```bash
# Generate from different apps
./run_agent.sh --har samples/asana.har --output asana_backend
./run_agent.sh --har samples/github.har --output github_backend
./run_agent.sh --har samples/trello.har --output trello_backend
```

### Verbose Logging

```bash
./run_agent.sh --har samples/app.har --output backend --verbose
```

---

## 🤝 Support

### Common Commands Reference

```bash
# Create virtual environment
python3 -m venv venv && source venv/bin/activate

# Install agent dependencies
pip install click loguru rich pyyaml

# Run agent
./run_agent.sh --har samples/app.har --output backend

# Install backend dependencies
cd backend && pip install -r requirements.txt

# Run backend
cd app && export PYTHONPATH="${PYTHONPATH}:$(pwd)/.." && uvicorn main:app --reload

# Run tests
pytest tests/ -v

# Docker deployment
cd docker && docker-compose up -d
```

---

## 📄 License

MIT License - See LICENSE file for details

---

## 🎉 Getting Started Now

```bash
# 1. Install dependencies
python3 -m venv venv
source venv/bin/activate
pip install click loguru rich pyyaml

# 2. Try with example HAR
./run_agent.sh --har samples/test_app.har --output my_first_backend

# 3. Explore generated code
cd my_first_backend && ls -la

# 4. Run it
cd app
export PYTHONPATH="${PYTHONPATH}:$(pwd)/.."
python3 -m uvicorn main:app --reload

# 5. Open in browser
xdg-open http://localhost:8000/docs
```

**That's it! You now have a complete, working backend! 🚀**

---

**Built for developers who want to move fast!** ⚡

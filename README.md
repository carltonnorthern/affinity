# Media Recommendation Platform

A web application that imports users' liked media from various platforms (IMDB, Spotify, Letterboxd, etc.) and generates personalized recommendations using Claude AI.

## Features

- **Social Login**: Google OAuth authentication (Apple coming soon)
- **Platform Integrations**:
  - Spotify (OAuth) - Import liked songs and saved albums
  - IMDB (Scraping) - Import watchlist and ratings
  - Letterboxd (Scraping) - Import liked and rated films
- **AI Recommendations**: Personalized recommendations powered by Claude
- **Data Export**: GDPR-compliant data export

## Tech Stack

### Backend
- FastAPI (Python 3.11+)
- SQLAlchemy 2.0 with async PostgreSQL
- Celery with Redis for background tasks
- Claude API for recommendations

### Frontend
- React 18 with TypeScript
- Vite build tool
- Tailwind CSS
- React Query + Zustand for state

### Infrastructure
- PostgreSQL database
- Redis cache
- Docker/Docker Compose
- Terraform for AWS deployment

## Quick Start

### Prerequisites
- Docker and Docker Compose
- Node.js 20+ (for local frontend development)
- Python 3.11+ (for local backend development)

### Local Development

1. Clone the repository:
```bash
git clone <repository-url>
cd media-recommender
```

2. Copy environment variables:
```bash
cp backend/.env.example backend/.env
```

3. Edit `backend/.env` with your credentials:
- Google OAuth credentials
- Spotify OAuth credentials
- Anthropic API key

4. Start all services:
```bash
docker-compose up -d
```

5. For development with hot reload:
```bash
# Terminal 1: Backend
cd backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# Terminal 2: Frontend
cd frontend
npm install
npm run dev
```

6. Access the application:
- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs

## API Documentation

The API documentation is available at `/docs` (Swagger UI) or `/redoc` (ReDoc) when running the backend.

### Key Endpoints

- `POST /api/v1/auth/google` - Google OAuth login
- `GET /api/v1/platforms` - List available platforms
- `GET /api/v1/platforms/connected` - List user's connected platforms
- `POST /api/v1/platforms/{platform}/sync` - Sync platform data
- `GET /api/v1/likes` - Get user's likes
- `POST /api/v1/recommendations/generate` - Generate AI recommendations
- `GET /api/v1/recommendations` - Get recommendations

## Configuration

### OAuth Setup

#### Google OAuth
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing
3. Enable Google+ API
4. Create OAuth 2.0 credentials
5. Add authorized redirect URI: `http://localhost:8000/api/v1/auth/google/callback`

#### Spotify OAuth
1. Go to [Spotify Developer Dashboard](https://developer.spotify.com/dashboard/)
2. Create a new application
3. Add redirect URI: `http://localhost:8000/api/v1/platforms/spotify/callback`

### Claude API
1. Get an API key from [Anthropic Console](https://console.anthropic.com/)
2. Add it to your `.env` file

## Deployment

### AWS Deployment with Terraform

1. Configure AWS credentials:
```bash
aws configure
```

2. Create S3 bucket for Terraform state:
```bash
aws s3 mb s3://media-recommender-terraform-state
```

3. Initialize and apply Terraform:
```bash
cd infrastructure/terraform
terraform init
terraform plan
terraform apply
```

### Environment Variables for Production

| Variable | Description |
|----------|-------------|
| `SECRET_KEY` | JWT signing key (generate a secure random key) |
| `DATABASE_URL` | PostgreSQL connection string |
| `REDIS_URL` | Redis connection string |
| `GOOGLE_CLIENT_ID` | Google OAuth client ID |
| `GOOGLE_CLIENT_SECRET` | Google OAuth client secret |
| `SPOTIFY_CLIENT_ID` | Spotify OAuth client ID |
| `SPOTIFY_CLIENT_SECRET` | Spotify OAuth client secret |
| `ANTHROPIC_API_KEY` | Claude API key |

## Project Structure

```
media-recommender/
├── frontend/
│   ├── src/
│   │   ├── components/    # Reusable UI components
│   │   ├── pages/         # Page components
│   │   ├── hooks/         # Custom React hooks
│   │   ├── services/      # API client
│   │   ├── stores/        # Zustand stores
│   │   └── types/         # TypeScript types
│   ├── package.json
│   └── vite.config.ts
│
├── backend/
│   ├── app/
│   │   ├── api/           # FastAPI routes
│   │   ├── core/          # Config, security, database
│   │   ├── models/        # SQLAlchemy models
│   │   ├── schemas/       # Pydantic schemas
│   │   ├── services/      # Business logic
│   │   └── workers/       # Celery tasks
│   ├── requirements.txt
│   └── Dockerfile
│
├── infrastructure/
│   └── terraform/         # AWS infrastructure as code
│
├── docker-compose.yml     # Production compose
├── docker-compose.dev.yml # Development overrides
└── README.md
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests: `pytest` (backend), `npm test` (frontend)
5. Submit a pull request

## License

MIT License

# Fitbit2TgglTrack

A Google Cloud Function that automatically synchronizes sleep data from Fitbit to Toggl Track, creating time entries for sleep and nap periods.

## Features

- **Automated Sync**: Automatically syncs sleep data from Fitbit to Toggl Track
- **Duplicate Prevention**: Checks for existing entries to prevent duplicates
- **PKCE Security**: Uses PKCE (Proof Key for Code Exchange) for secure OAuth2 authentication
- **Persistent Authentication**: Automatic token refresh with Google Secret Manager
- **Flexible Scheduling**: Runs every 4 hours (2am, 6am, 10am, 2pm, 6pm, 10pm JST)
- **Modular Architecture**: Clean, maintainable code with separate client classes
- **Error Handling**: Comprehensive error handling and logging
- **Auto Recovery**: Automatic recovery from token expiration

## Architecture

The project uses a modular structure:

```
fitbit2tgtr-pub/
├── main.py                    # Cloud Function entry point
├── config.py                  # Configuration management
├── fitbit_client.py           # Fitbit API client with PKCE support
├── toggl_client.py            # Toggl Track API client
├── sync_service.py            # Main synchronization logic
├── get_auth_code.py           # Helper script to get Fitbit auth code
├── cleanup_auth_code.py       # Helper script to clean up auth code
├── cleanup_refresh_token.py   # Helper script to clean up refresh token
├── generate_pkce.py           # PKCE用のCode VerifierとCode Challengeを生成
├── requirements.txt           # Python dependencies
├── deploy.sh                  # Deployment script
├── setup_scheduler.sh         # Scheduler設定スクリプト
├── update_scheduler.sh        # Scheduler更新スクリプト
├── test_cloud_function.sh     # Test script for direct function calls
├── test_pubsub_function.sh    # Test script for Pub/Sub triggers
├── test_sync.py               # Unit tests for sync service
├── LICENSE                    # License file
├── CONTRIBUTING.md            # Contributing guidelines
├── README_UPDATES.md          # README更新履歴
└── README.md                  # This file
```

## Setup

### Prerequisites

1. **Google Cloud Platform account** with billing enabled
2. **Fitbit developer account** and app
3. **Toggl Track account** with API token
4. **gcloud CLI** installed and configured

### 1. Clone and Setup

```bash
git clone <repository-url>
cd fitbit2tgtr-pub
cp .env.example .env
```

### 2. Configure Environment Variables

Edit `.env` file with your actual values:

```bash
# Fitbit API credentials
FITBIT_CLIENT_ID=your_client_id_here
FITBIT_CLIENT_SECRET=your_client_secret_here
FITBIT_AUTH_CODE=your_auth_code_here
FITBIT_CODE_VERIFIER=your_code_verifier_here

# Toggl Track API credentials
TOGGL_API_TOKEN=your_toggl_api_token_here
TOGGL_WORKSPACE_ID=your_workspace_id_here
TOGGL_PROJECT_ID=your_project_id_here

# Google Cloud Project
GCP_PROJECT=your_gcp_project_id_here
```

### 3. Get Fitbit API Credentials

1. Go to [Fitbit Developer Console](https://dev.fitbit.com/)
2. Create a new app or use existing one
3. Set redirect URI to `http://localhost:8080/`
4. Copy Client ID and Client Secret to `.env`

### 4. Get Fitbit Authorization Code

Run the helper script to get authorization code:

```bash
python get_auth_code.py
```

Follow the instructions to:
1. Open the generated URL in browser
2. Login to Fitbit and authorize the app
3. Copy the `code` parameter from redirect URL
4. Update `FITBIT_AUTH_CODE` and `FITBIT_CODE_VERIFIER` in `.env`

### 5. Get Toggl Track API Token

1. Go to [Toggl Track Profile](https://track.toggl.com/profile)
2. Copy your API token
3. Get your workspace ID and project ID from Toggl Track
4. Update `.env` with these values

### 6. Deploy to Google Cloud

```bash
./deploy.sh
```

The script will:
- Enable required Google Cloud APIs
- Set up Secret Manager permissions
- Deploy the Cloud Function
- Configure Pub/Sub trigger

### 7. Test the Deployment

Test via Pub/Sub message:

```bash
./test_pubsub_function.sh
```

Or test directly:

```bash
./test_cloud_function.sh
```

## Usage

### Automatic Scheduling

The function runs automatically once daily:
- 10:00 AM JST

### Manual Trigger

You can manually trigger the sync by sending a Pub/Sub message:

```bash
gcloud pubsub topics publish fitbit-sync-topic \
  --project=your-project-id \
  --message='{"trigger":"manual"}'
```

## How It Works

1. **Authentication**: Uses PKCE for secure OAuth2 authentication with Fitbit
2. **Token Management**: Automatically refreshes tokens and stores them in Google Secret Manager
3. **Data Sync**: Retrieves sleep data from Fitbit and creates time entries in Toggl Track
4. **Duplicate Prevention**: Checks existing entries to prevent duplicates
5. **Error Recovery**: Automatically recovers from token expiration and other errors

## Security Features

- **PKCE Support**: Enhanced security for OAuth2 flow
- **Secret Manager**: Secure storage of refresh tokens
- **Environment Variables**: Sensitive data stored in environment variables
- **No Hardcoded Secrets**: All credentials externalized

## Troubleshooting

### Common Issues

1. **"invalid_grant" Error**: 
   - Your Fitbit refresh token has expired
   - Run `python get_auth_code.py` to get a new authorization code
   - Update `.env` and redeploy

2. **"Redirect_uri mismatch"**:
   - Ensure your Fitbit app redirect URI is set to `http://localhost:8080/`
   - Get a new authorization code after updating the redirect URI

3. **"Authorization code verifier invalid"**:
   - The authorization code and code verifier don't match
   - Get a new authorization code using `python get_auth_code.py`

### Logs

Check function logs:

```bash
gcloud functions logs read fitbit2toggltrack \
  --project=your-project-id \
  --region=asia-northeast2 \
  --limit=20
```

## Development

### Local Testing

```bash
# Install dependencies
pip install -r requirements.txt

# Test sync locally
python test_sync.py
```

### Code Structure

- `main.py`: Cloud Function entry point
- `config.py`: Environment variable management
- `fitbit_client.py`: Fitbit API client with PKCE support
- `toggl_client.py`: Toggl Track API client
- `sync_service.py`: Main synchronization logic

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For issues and questions:
1. Check the troubleshooting section
2. Review the logs
3. Open an issue on GitHub

## Changelog

### v2.1.0 (Persistent Authentication)
- Added PKCE support for enhanced security
- Implemented persistent authentication with Google Secret Manager
- Added automatic token refresh
- Improved error handling and recovery

### v2.0.0 (Modular Architecture)
- Refactored into modular structure
- Added comprehensive error handling
- Improved logging and monitoring
- Enhanced duplicate prevention

### v1.0.0 (Initial Release)
- Basic Fitbit to Toggl Track synchronization
- Cloud Function deployment
- Pub/Sub trigger support
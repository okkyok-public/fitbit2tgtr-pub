# Contributing to Fitbit2TgglTrack

Thank you for your interest in contributing to Fitbit2TgglTrack! This document provides guidelines for contributing to the project.

## Getting Started

1. Fork the repository
2. Clone your fork: `git clone https://github.com/your-username/fitbit2tgtr.git`
3. Create a feature branch: `git checkout -b feature/your-feature-name`
4. Set up the development environment:
   ```bash
   cp .env.example .env
   # Edit .env with your test credentials
   pip install -r requirements.txt
   ```

## Development Guidelines

### Code Style

- Follow PEP 8 for Python code
- Use meaningful variable and function names
- Add docstrings to all functions and classes
- Keep functions small and focused

### Testing

- Test your changes locally before submitting
- Use the provided test scripts:
  - `python test_sync.py` - Test sync functionality
  - `./test_cloud_function.sh` - Test Cloud Function
  - `./test_pubsub_function.sh` - Test Pub/Sub trigger

### Security

- Never commit sensitive information (API keys, tokens, etc.)
- Use environment variables for all configuration
- Follow OAuth2 best practices

## Pull Request Process

1. **Create a Pull Request**: Use a descriptive title and description
2. **Test Thoroughly**: Ensure your changes work correctly
3. **Update Documentation**: Update README.md if needed
4. **Check CI**: Ensure all checks pass
5. **Respond to Feedback**: Address any review comments

### PR Template

```markdown
## Description
Brief description of changes

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update

## Testing
- [ ] Tested locally
- [ ] Tested with Cloud Function
- [ ] Updated tests if needed

## Checklist
- [ ] Code follows project style guidelines
- [ ] Self-review completed
- [ ] Documentation updated
- [ ] No sensitive information committed
```

## Issue Reporting

When reporting issues, please include:

1. **Environment**: OS, Python version, gcloud version
2. **Steps to Reproduce**: Clear steps to reproduce the issue
3. **Expected Behavior**: What should happen
4. **Actual Behavior**: What actually happens
5. **Logs**: Relevant log output (remove sensitive information)
6. **Screenshots**: If applicable

## Feature Requests

For feature requests, please:

1. Check existing issues first
2. Provide a clear description of the feature
3. Explain the use case and benefits
4. Consider implementation complexity

## Code of Conduct

- Be respectful and inclusive
- Focus on constructive feedback
- Help others learn and grow
- Follow the project's coding standards

## Questions?

If you have questions about contributing:

1. Check existing issues and discussions
2. Open a new issue with the "question" label
3. Join our community discussions

Thank you for contributing to Fitbit2TgglTrack! 🚀

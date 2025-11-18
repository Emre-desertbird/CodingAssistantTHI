import json
import os
import sys
from unittest.mock import patch

# ------------------------------------------------------------
# Groq API Test Suite
# ------------------------------------------------------------
# Comprehensive test runner for the Groq API Flask application.
# Tests all application layers without external testing frameworks.
#
# Test Coverage:
# - Application endpoints and health checks
# - Controller request validation and error handling
# - Service layer business logic and input validation
# - Content cleaning and think tag removal
# ------------------------------------------------------------

from app import create_app
from groq_controller import GroqController
from groq_service import GroqService


def test_health_endpoint():
    """Test health endpoint returns proper response structure."""
    print("Testing health endpoint...")
    
    app = create_app()
    client = app.test_client()
    
    response = client.get('/health')
    assert response.status_code == 200
    
    data = json.loads(response.data)
    assert data['status'] == 'healthy'
    assert data['service'] == 'groq-api'
    print("PASS: Health endpoint test passed")


def test_groq_endpoint_validation():
    """Test GROQ endpoint input validation and error handling."""
    print("Testing GROQ endpoint validation...")
    
    app = create_app()
    client = app.test_client()
    
    # Test missing message field
    response = client.post('/groq', json={})
    assert response.status_code == 400
    
    # Test empty message content
    response = client.post('/groq', json={"message": "   "})
    assert response.status_code == 400
    print("PASS: GROQ endpoint validation test passed")


def test_groq_endpoint_success():
    """Test GROQ endpoint with valid requests and mocked service."""
    print("Testing GROQ endpoint success case...")
    
    app = create_app()
    client = app.test_client()
    
    # Mock service layer to prevent external API calls
    with patch('groq_service.GroqService.get_chat_completion') as mock_service:
        mock_service.return_value = {"response": "Mocked response"}
        
        response = client.post('/groq', json={"message": "Test message"})
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['response'] == "Mocked response"
    
    print("PASS: GROQ endpoint success test passed")


def test_service_validation():
    """Test service layer input validation and error handling."""
    print("Testing service validation...")
    
    # Store original API key for restoration
    original_api_key = os.environ.get('GROQ_API_KEY')
    
    try:
        # Test service initialization without API key
        if 'GROQ_API_KEY' in os.environ:
            del os.environ['GROQ_API_KEY']
        
        try:
            GroqService()
            assert False, "Service should require GROQ_API_KEY"
        except ValueError:
            pass  # Expected behavior
        
        # Restore API key for remaining tests
        if original_api_key:
            os.environ['GROQ_API_KEY'] = original_api_key
        
        service = GroqService()
        
        # Test empty message validation
        try:
            service.get_chat_completion("")
            assert False, "Service should reject empty messages"
        except ValueError:
            pass  # Expected behavior
        
        # Test whitespace-only message validation
        try:
            service.get_chat_completion("   ")
            assert False, "Service should reject whitespace-only messages"
        except ValueError:
            pass  # Expected behavior
        
        print("PASS: Service validation test passed")
        
    finally:
        # Ensure API key is always restored
        if original_api_key and 'GROQ_API_KEY' not in os.environ:
            os.environ['GROQ_API_KEY'] = original_api_key


def test_think_tag_removal():
    """Test think tag removal functionality from service responses."""
    print("Testing think tag removal...")
    
    service = GroqService()
    
    # Test single think tag removal
    test_content = "Hello<think>Internal thought</think> world!"
    result = service._remove_think_tags(test_content)
    assert result == "Hello world!"
    
    # Test multiple think tag removal
    complex_content = "Start<think>think1</think> middle<think>think2</think> end"
    result = service._remove_think_tags(complex_content)
    assert result == "Start middle end"
    
    # Test content without think tags
    clean_content = "Simple message without think tags"
    result = service._remove_think_tags(clean_content)
    assert result == clean_content
    
    print("PASS: Think tag removal test passed")


def main():
    """Run all tests and report results."""
    print("Running Groq API Tests")
    print("=" * 50)
    
    tests = [
        test_health_endpoint,
        test_groq_endpoint_validation,
        test_groq_endpoint_success,
        test_service_validation,
        test_think_tag_removal
    ]
    
    failed_tests = []
    
    for test in tests:
        try:
            test()
        except Exception as e:
            print(f"FAIL: {test.__name__} failed: {e}")
            failed_tests.append(test.__name__)
    
    print("=" * 50)
    if failed_tests:
        print(f"Tests failed: {', '.join(failed_tests)}")
        return 1
    else:
        print("All tests passed!")
        return 0


if __name__ == "__main__":
    sys.exit(main())
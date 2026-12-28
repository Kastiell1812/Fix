#!/usr/bin/env python3

import requests
import sys
import json
import time
from datetime import datetime
import tempfile
import os

class TaskPayAPITester:
    def __init__(self, base_url=None):
        base_url = base_url or os.environ.get("BACKEND_URL", "http://localhost:8000")
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.session = requests.Session()  # Use session to handle cookies
        self.admin_session = requests.Session()  # Separate session for admin
        self.user_id = None
        self.admin_id = None
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_test(self, name, success, details="", error=""):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f"✅ {name}")
        else:
            print(f"❌ {name} - {error}")
        
        self.test_results.append({
            "test": name,
            "success": success,
            "details": details,
            "error": error,
            "timestamp": datetime.now().isoformat()
        })

    def run_test(self, name, method, endpoint, expected_status, data=None, files=None, headers=None, use_admin=False):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        test_headers = {}
        
        if headers:
            test_headers.update(headers)
        
        # Use appropriate session (admin or user)
        session = self.admin_session if use_admin else self.session
        
        # Only set Content-Type for JSON requests
        if not files and data:
            test_headers['Content-Type'] = 'application/json'

        try:
            if method == 'GET':
                response = session.get(url, headers=test_headers)
            elif method == 'POST':
                if files:
                    response = session.post(url, data=data, files=files, headers=test_headers)
                else:
                    response = session.post(url, json=data, headers=test_headers)
            elif method == 'PUT':
                response = session.put(url, json=data, headers=test_headers)
            elif method == 'DELETE':
                response = session.delete(url, headers=test_headers)

            success = response.status_code == expected_status
            details = f"Status: {response.status_code}"
            
            if success:
                try:
                    response_data = response.json()
                    self.log_test(name, True, details)
                    return True, response_data
                except:
                    self.log_test(name, True, details)
                    return True, {}
            else:
                error_msg = f"Expected {expected_status}, got {response.status_code}"
                try:
                    error_detail = response.json().get('detail', '')
                    if error_detail:
                        error_msg += f" - {error_detail}"
                except:
                    pass
                self.log_test(name, False, details, error_msg)
                return False, {}

        except Exception as e:
            self.log_test(name, False, "", str(e))
            return False, {}

    def test_seed_data(self):
        """Test seeding initial data"""
        print("\n🌱 Testing seed data...")
        success, response = self.run_test(
            "Seed initial data",
            "POST",
            "seed",
            200
        )
        return success

    def test_user_registration(self):
        """Test user registration"""
        print("\n👤 Testing user registration...")
        timestamp = int(time.time())
        
        success, response = self.run_test(
            "User registration",
            "POST",
            "auth/register",
            200,
            data={
                "email": f"testuser{timestamp}@example.com",
                "password": "testpass123",
                "name": "Test User",
                "nickname": f"testuser{timestamp}"
            }
        )
        
        if success and 'user_id' in response:
            self.user_id = response['user_id']
            print(f"   User ID: {self.user_id}")
        
        return success

    def test_user_login(self):
        """Test user login"""
        print("\n🔐 Testing user login...")
        timestamp = int(time.time())
        
        success, response = self.run_test(
            "User login",
            "POST",
            "auth/login",
            200,
            data={
                "email": f"testuser{timestamp}@example.com",
                "password": "testpass123"
            }
        )
        
        return success

    def test_admin_login(self):
        """Test admin login"""
        print("\n👑 Testing admin login...")
        success, response = self.run_test(
            "Admin login",
            "POST",
            "auth/login",
            200,
            data={
                "email": os.environ.get("ADMIN_EMAIL", "admin@task-pay.eu"),
                "password": os.environ.get("ADMIN_PASSWORD", "admin-test-pass")
            },
            use_admin=True  # Use admin session
        )
        
        if success and 'user_id' in response:
            self.admin_id = response['user_id']
            print(f"   Admin ID: {self.admin_id}")
        
        return success

    def test_auth_me(self):
        """Test getting current user"""
        print("\n🔍 Testing auth/me...")
        success, response = self.run_test(
            "Get current user",
            "GET",
            "auth/me",
            200
        )
        return success

    def test_tasks_crud(self):
        """Test task CRUD operations"""
        print("\n📋 Testing task operations...")
        
        # Get tasks
        success, tasks = self.run_test(
            "Get tasks list",
            "GET",
            "tasks",
            200
        )
        
        if not success:
            return False
        
        if len(tasks) > 0:
            task_id = tasks[0]['task_id']
            success, task = self.run_test(
                "Get single task",
                "GET",
                f"tasks/{task_id}",
                200
            )
            return success
        
        return True

    def test_admin_tasks(self):
        """Test admin task management"""
        print("\n🛠️ Testing admin task management...")
        
        # Get admin tasks
        success, tasks = self.run_test(
            "Admin get tasks",
            "GET",
            "admin/tasks",
            200,
            use_admin=True
        )
        
        if not success:
            return False
        
        # Create new task
        timestamp = int(time.time())
        success, new_task = self.run_test(
            "Admin create task",
            "POST",
            "admin/tasks",
            200,
            data={
                "title": f"Test Task {timestamp}",
                "description": "Test task description",
                "platform": "youtube",
                "reward_points": 10,
                "task_link": "https://youtube.com/test"
            },
            use_admin=True
        )
        
        if success and 'task_id' in new_task:
            task_id = new_task['task_id']
            
            # Update task
            success, updated_task = self.run_test(
                "Admin update task",
                "PUT",
                f"admin/tasks/{task_id}",
                200,
                data={
                    "title": f"Updated Test Task {timestamp}",
                    "reward_points": 15
                },
                use_admin=True
            )
            
            if success:
                # Delete task
                success, _ = self.run_test(
                    "Admin delete task",
                    "DELETE",
                    f"admin/tasks/{task_id}",
                    200,
                    use_admin=True
                )
        
        return success

    def test_submissions(self):
        """Test submission workflow"""
        print("\n📤 Testing submissions...")
        
        # Get tasks first
        success, tasks = self.run_test(
            "Get tasks for submission",
            "GET",
            "tasks",
            200
        )
        
        if not success or len(tasks) == 0:
            print("   No tasks available for submission test")
            return True
        
        task_id = tasks[0]['task_id']
        
        # Create a test image file
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp_file:
            # Create a simple 1x1 PNG
            png_data = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\tpHYs\x00\x00\x0b\x13\x00\x00\x0b\x13\x01\x00\x9a\x9c\x18\x00\x00\x00\x0cIDATx\x9cc```\x00\x00\x00\x04\x00\x01\xdd\x8d\xb4\x1c\x00\x00\x00\x00IEND\xaeB`\x82'
            tmp_file.write(png_data)
            tmp_file_path = tmp_file.name
        
        try:
            # Submit task
            with open(tmp_file_path, 'rb') as f:
                success, submission = self.run_test(
                    "Create submission",
                    "POST",
                    f"submissions?task_id={task_id}",
                    200,
                    files={'screenshot': f}
                )
            
            if success:
                # Get my submissions
                success, submissions = self.run_test(
                    "Get my submissions",
                    "GET",
                    "submissions/my",
                    200
                )
        
        finally:
            # Clean up temp file
            os.unlink(tmp_file_path)
        
        return success

    def test_admin_submissions(self):
        """Test admin submission review"""
        print("\n👨‍💼 Testing admin submission review...")
        
        # Get admin submissions
        success, submissions = self.run_test(
            "Admin get submissions",
            "GET",
            "admin/submissions",
            200,
            use_admin=True
        )
        
        if success and len(submissions) > 0:
            # Find a pending submission
            pending_subs = [s for s in submissions if s['status'] == 'pending']
            if pending_subs:
                sub_id = pending_subs[0]['submission_id']
                
                # Approve submission
                success, _ = self.run_test(
                    "Admin approve submission",
                    "PUT",
                    f"admin/submissions/{sub_id}",
                    200,
                    data={
                        "status": "approved",
                        "admin_note": "Test approval"
                    },
                    use_admin=True
                )
        
        return success

    def test_profile_update(self):
        """Test profile update"""
        print("\n👤 Testing profile update...")
        
        success, response = self.run_test(
            "Update profile",
            "PUT",
            "auth/profile",
            200,
            data={
                "payout_method": "blik",
                "payout_details": "123456789"
            }
        )
        
        return success

    def test_withdrawals(self):
        """Test withdrawal workflow"""
        print("\n💰 Testing withdrawals...")
        
        # Get my withdrawals
        success, withdrawals = self.run_test(
            "Get my withdrawals",
            "GET",
            "withdrawals/my",
            200
        )
        
        if not success:
            return False
        
        # Try to create withdrawal (might fail due to insufficient balance)
        success, response = self.run_test(
            "Create withdrawal",
            "POST",
            "withdrawals",
            400,  # Expecting 400 due to insufficient balance
            data={
                "amount": 20
            }
        )
        
        # This is expected to fail, so we return True
        return True

    def test_admin_stats(self):
        """Test admin statistics"""
        print("\n📊 Testing admin statistics...")
        
        success, stats = self.run_test(
            "Admin get stats",
            "GET",
            "admin/stats",
            200,
            use_admin=True
        )
        
        if success:
            print(f"   Total users: {stats.get('total_users', 0)}")
            print(f"   Total tasks: {stats.get('total_tasks', 0)}")
            print(f"   Pending submissions: {stats.get('pending_submissions', 0)}")
            print(f"   Pending withdrawals: {stats.get('pending_withdrawals', 0)}")
        
        return success

    def test_admin_users(self):
        """Test admin user management"""
        print("\n👥 Testing admin user management...")
        
        success, users = self.run_test(
            "Admin get users",
            "GET",
            "admin/users",
            200,
            use_admin=True
        )
        
        if success:
            print(f"   Found {len(users)} users")
        
        return success

    def test_admin_withdrawals(self):
        """Test admin withdrawal management"""
        print("\n💳 Testing admin withdrawal management...")
        
        success, withdrawals = self.run_test(
            "Admin get withdrawals",
            "GET",
            "admin/withdrawals",
            200,
            use_admin=True
        )
        
        return success

    def run_all_tests(self):
        """Run all tests"""
        print(f"🚀 Starting TaskPay API Tests")
        print(f"Backend URL: {self.base_url}")
        print("=" * 50)
        
        # Test basic functionality
        if not self.test_seed_data():
            print("❌ Seed data failed - stopping tests")
            return False
        
        # Test user registration and login
        if not self.test_user_registration():
            print("❌ User registration failed - stopping tests")
            return False
        
        # Test admin login
        if not self.test_admin_login():
            print("❌ Admin login failed - stopping tests")
            return False
        
        # Test authenticated endpoints
        self.test_auth_me()
        self.test_tasks_crud()
        self.test_submissions()
        self.test_profile_update()
        self.test_withdrawals()
        
        # Test admin endpoints
        self.test_admin_tasks()
        self.test_admin_submissions()
        self.test_admin_stats()
        self.test_admin_users()
        self.test_admin_withdrawals()
        
        # Print results
        print("\n" + "=" * 50)
        print(f"📊 Test Results: {self.tests_passed}/{self.tests_run} passed")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All tests passed!")
            return True
        else:
            print(f"⚠️  {self.tests_run - self.tests_passed} tests failed")
            return False

def main():
    tester = TaskPayAPITester()
    success = tester.run_all_tests()
    
    # Save detailed results
    results = {
        "timestamp": datetime.now().isoformat(),
        "total_tests": tester.tests_run,
        "passed_tests": tester.tests_passed,
        "success_rate": (tester.tests_passed / tester.tests_run * 100) if tester.tests_run > 0 else 0,
        "test_details": tester.test_results
    }
    
    results_path = os.environ.get("TEST_RESULTS_PATH", "backend_test_results.json")
    with open(results_path, "w") as f:
        json.dump(results, f, indent=2)
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())
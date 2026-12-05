import random
from playwright.sync_api import Page, expect

def test_example(page: Page) -> None:
    username = f"playwright{random.randint(1, 99999)}"
    title = f"test post{random.randint(1, 99999)}"

#Register & Login
    page.goto("http://127.0.0.1:8000/login")
    page.get_by_role("link", name="Register").click()
    page.get_by_role("textbox", name="Username").click()
    page.get_by_role("textbox", name="Username").fill(username)
    page.get_by_role("textbox", name="Email").click()
    page.get_by_role("textbox", name="Email").fill(f"{username}@gmail.com")
    page.get_by_role("textbox", name="Password").click()
    page.get_by_role("textbox", name="Password").fill("playwright")
    page.get_by_role("button", name="Create account").click()
    page.get_by_role("textbox", name="Username").click()
    page.get_by_role("textbox", name="Username").fill(username)
    page.get_by_role("textbox", name="Password").click()
    page.get_by_role("textbox", name="Password").fill("playwright")
    page.get_by_role("textbox", name="Password").press("Enter")

#Create post
    page.get_by_role("textbox", name="Title").click()
    page.get_by_role("textbox", name="Title").fill(f"{title} playwright test")
    page.get_by_role("textbox", name="Body").click()
    page.get_by_role("textbox", name="Body").fill("this is a playwright test")
    page.get_by_role("button", name="Post").click()

#Create comment
    page.get_by_role("link", name="playwright").click()
    page.get_by_role("textbox", name="Comment").click()
    page.get_by_role("textbox", name="Comment").fill("what is a playwright test?\n")
    page.get_by_role("button", name="Comment").click()
    page.get_by_role("link", name="Back to all posts").click()

#Profile
    page.get_by_role("link", name="Profile").click()
    page.get_by_role("link", name="Forum").click()

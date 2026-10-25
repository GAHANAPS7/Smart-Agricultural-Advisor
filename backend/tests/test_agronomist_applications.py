import io
import datetime
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.deps import get_current_user
from app.models.models import User, AgronomistApplication, Farm, Field, Notification
from app.services.alerts_engine import evaluate_forecast_rules, create_and_notify_alerts
from app.services.notifications import notify_agronomist_application_status


def test_agronomist_application_public_submission(client, db):
    resume_content = b"%PDF-1.4 dummy resume content for testing"
    files = {
        "resume": ("resume.pdf", io.BytesIO(resume_content), "application/pdf")
    }
    data = {
        "full_name": "Dr. Sarah Green",
        "email": "sarah.green@agri-example.com",
        "qualification": "Ph.D. in Plant Pathology",
        "experience": "8 years in crop disease diagnostics",
        "country_code": "+91",
        "mobile_no": "9876543210",
        "dob": "1988-06-15",
    }

    res = client.post("/auth/agronomist-apply", data=data, files=files)
    assert res.status_code == 201, res.text
    resp_data = res.json()
    assert resp_data["status"] == "pending"
    assert resp_data["email"] == "sarah.green@agri-example.com"
    assert resp_data["full_name"] == "Dr. Sarah Green"
    assert "resume_filename" in resp_data

    # Verify stored in database
    app_db = db.query(AgronomistApplication).filter(AgronomistApplication.email == "sarah.green@agri-example.com").first()
    assert app_db is not None
    assert app_db.qualification == "Ph.D. in Plant Pathology"
    assert "9876543210" in app_db.mobile_no
    assert app_db.status == "pending"


def test_agronomist_application_duplicate_rejected(client, db):
    resume_content = b"%PDF-1.4 dummy resume"
    files1 = {"resume": ("resume.pdf", io.BytesIO(resume_content), "application/pdf")}
    files2 = {"resume": ("resume.pdf", io.BytesIO(resume_content), "application/pdf")}
    data = {
        "full_name": "Dr. Sarah Green",
        "email": "duplicate.green@agri-example.com",
        "qualification": "Ph.D. in Plant Pathology",
        "experience": "8 years",
        "country_code": "+91",
        "mobile_no": "9876543210",
        "dob": "1988-06-15",
    }

    # First submission -> 201 Created
    res1 = client.post("/auth/agronomist-apply", data=data, files=files1)
    assert res1.status_code == 201

    # Second submission with same email -> 400 Bad Request
    res2 = client.post("/auth/agronomist-apply", data=data, files=files2)
    assert res2.status_code == 400
    assert "already been submitted" in res2.json()["detail"].lower()


def test_admin_manage_agronomist_applications(client, db, test_admin):
    # Submit application to manage
    resume_content = b"%PDF-1.4 dummy resume content for testing"
    files = {"resume": ("resume.pdf", io.BytesIO(resume_content), "application/pdf")}
    data = {
        "full_name": "Dr. Alan Turing",
        "email": "alan.turing@agri-example.com",
        "qualification": "M.Sc. Agronomy",
        "experience": "5 years precision farming",
        "country_code": "+91",
        "mobile_no": "9876543211",
        "dob": "1990-01-01",
    }
    client.post("/auth/agronomist-apply", data=data, files=files)

    app.dependency_overrides[get_current_user] = lambda: test_admin

    # List applications
    res = client.get("/admin/agronomist-applications")
    assert res.status_code == 200
    apps = res.json()
    assert len(apps) >= 1
    alan = next((a for a in apps if a["email"] == "alan.turing@agri-example.com"), None)
    assert alan is not None
    app_id = alan["id"]

    # Put application on Hold
    hold_res = client.post(f"/admin/agronomist-applications/{app_id}/action", json={"action": "hold", "review_notes": "Awaiting referee letter"})
    assert hold_res.status_code == 200
    assert hold_res.json()["status"] == "hold"

    # Accept application -> creates active Agronomist user
    accept_res = client.post(f"/admin/agronomist-applications/{app_id}/action", json={"action": "accept", "review_notes": "Credentials verified"})
    assert accept_res.status_code == 200
    assert accept_res.json()["status"] in ["approved", "accepted"]

    # Verify user was created in Users table
    new_user = db.query(User).filter(User.email == "alan.turing@agri-example.com").first()
    assert new_user is not None
    assert new_user.role == "agronomist"
    assert new_user.full_name == "Dr. Alan Turing"
    assert new_user.active is True

    # Check resume download
    resume_res = client.get(f"/admin/agronomist-applications/{app_id}/resume")
    assert resume_res.status_code == 200
    assert resume_res.content == b"%PDF-1.4 dummy resume content for testing"


def test_field_share_weather_to_agronomist(client, db, test_user, test_agronomist):
    # Create farm and field
    farm = Farm(name="Green Meadows", operator_name=test_user.username, location="Hoskote")
    db.add(farm)
    db.commit()

    field = Field(
        farm_id=farm.id,
        name="Block North",
        current_crop="Wheat",
        lat=12.9716,
        lng=77.5946,
    )
    db.add(field)
    db.commit()

    app.dependency_overrides[get_current_user] = lambda: test_user

    res = client.post(f"/fields/{field.id}/share-weather")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert "weather" in data["message"].lower() or "shared" in data["message"].lower()
    assert data["field_id"] == field.id


def test_rain_forecast_48h_alert_rule(db, test_user):
    farm = Farm(name="Rain Test Farm", operator_name=test_user.username, location="Bangalore Rural")
    db.add(farm)
    db.commit()

    field = Field(
        farm_id=farm.id,
        name="Rain Field",
        current_crop="Corn",
        lat=12.97,
        lng=77.59,
    )
    db.add(field)
    db.commit()

    # Weather daily forecast with rain in next 48 hours
    today_str = datetime.date.today().isoformat()
    tomorrow_str = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
    daily_forecast = [
        {
            "date": today_str,
            "precipitation_mm": 15.5,
            "precipitation_probability_pct": 80,
            "temp_max_c": 28.0,
            "temp_min_c": 21.0,
            "wind_speed_kmh": 12.0,
        },
        {
            "date": tomorrow_str,
            "precipitation_mm": 5.0,
            "precipitation_probability_pct": 60,
            "temp_max_c": 27.0,
            "temp_min_c": 20.0,
            "wind_speed_kmh": 10.0,
        },
    ]

    candidates = evaluate_forecast_rules({"daily": daily_forecast})
    assert len(candidates) >= 1
    rain_rule = next((c for c in candidates if c["rule"] == "rain_forecast_48h"), None)
    assert rain_rule is not None
    assert rain_rule["severity"] in ["warning", "high"]
    assert rain_rule["params"]["mm"] == 15.5

    # Persist and notify alerts
    count, alerts = create_and_notify_alerts(db, farm, candidates, source="weather", field_id=field.id)
    assert count >= 1
    db_alert = next((a for a in alerts if a.rule == "rain_forecast_48h"), None)
    assert db_alert is not None
    assert db_alert.field_id == field.id


def test_agronomist_application_notification_email_and_sms(client, db, test_admin, monkeypatch):
    """
    Verifies that when an admin accepts, holds, or rejects an agronomist application,
    both email and SMS notifications are formatted and dispatched to the applicant.
    """
    sent_emails = []
    sent_sms = []

    def mock_send_email(to_email, subject, plain_body, html_body):
        sent_emails.append({"to": to_email, "subject": subject, "plain": plain_body, "html": html_body})

    def mock_send_sms(phone, body):
        sent_sms.append({"to": phone, "body": body})

    monkeypatch.setattr("app.services.notifications.send_email_provider", mock_send_email)
    monkeypatch.setattr("app.services.notifications.send_sms_provider", mock_send_sms)
    # Ensure settings mimic configured providers
    monkeypatch.setattr("app.services.notifications.settings.SMTP_HOST", "smtp.test.com")
    monkeypatch.setattr("app.services.notifications.settings.SMTP_USER", "test@test.com")
    monkeypatch.setattr("app.services.notifications.settings.SMTP_PASSWORD", "secret")

    # 1. Create a test application
    app_record = AgronomistApplication(
        full_name="Dr. Jane Borlaug",
        email="jane.borlaug@agri-example.com",
        qualification="Ph.D. Agronomy",
        experience="10 years high-yield crops",
        country_code="+91",
        mobile_no="9123456789",
        dob="1985-04-12",
        status="pending",
    )
    db.add(app_record)
    db.commit()
    db.refresh(app_record)

    # 2. Admin puts application on HOLD
    res_hold = notify_agronomist_application_status(
        application=app_record,
        action="hold",
        notes="Please upload certified master's degree transcript",
        db=db,
    )
    assert res_hold["email"]["status"] == "sent"
    assert res_hold["sms"]["status"] == "sent"
    assert len(sent_emails) == 1
    assert "hold" in sent_emails[0]["subject"].lower()
    assert "Jane Borlaug" in sent_emails[0]["plain"]
    assert "transcript" in sent_emails[0]["plain"]
    assert len(sent_sms) == 1
    assert "hold" in sent_sms[0]["body"].lower()

    # 3. Admin REJECTS application
    sent_emails.clear()
    sent_sms.clear()
    res_reject = notify_agronomist_application_status(
        application=app_record,
        action="reject",
        notes="Does not meet minimum 5 years field experience requirement",
        db=db,
    )
    assert res_reject["email"]["status"] == "sent"
    assert res_reject["sms"]["status"] == "sent"
    assert len(sent_emails) == 1
    assert "Jane Borlaug" in sent_emails[0]["plain"]
    assert "regret" in sent_emails[0]["plain"].lower() or "unable" in sent_emails[0]["plain"].lower()
    assert len(sent_sms) == 1
    assert "regret" in sent_sms[0]["body"].lower()

    # 4. Admin ACCEPTS application via API endpoint
    app.dependency_overrides[get_current_user] = lambda: test_admin
    sent_emails.clear()
    sent_sms.clear()

    api_res = client.post(
        f"/admin/agronomist-applications/{app_record.id}/action",
        json={"action": "accept", "review_notes": "Welcome to the team!"},
    )
    assert api_res.status_code == 200
    assert api_res.json()["status"] in ["approved", "accepted"]

    # Verify email and SMS were dispatched
    assert len(sent_emails) == 1
    assert "accepted" in sent_emails[0]["subject"].lower() or "approved" in sent_emails[0]["subject"].lower()
    assert "jane.borlaug@agri-example.com" == sent_emails[0]["to"]
    assert len(sent_sms) == 1
    assert "+919123456789" in sent_sms[0]["to"]
    assert "approved" in sent_sms[0]["body"].lower() or "accepted" in sent_sms[0]["body"].lower()

    # Verify notifications saved in DB for the newly created user
    new_user = db.query(User).filter(User.email == "jane.borlaug@agri-example.com").first()
    assert new_user is not None
    db_notifs = db.query(Notification).filter(Notification.user_id == new_user.id).all()
    channels = {n.channel for n in db_notifs}
    assert "email" in channels
    assert "sms" in channels


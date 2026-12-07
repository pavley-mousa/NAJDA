import pytest

from models import Patient


def test_valid_patient_creation():
    p = Patient(
        patient_id="P-001",
        incident_id="INC-SYN-001",
        priority="critical",
        required_service="trauma",
        creation_time=0.0,
    )
    assert p.status == "created"
    assert p.assigned_hospital is None


def test_invalid_priority_rejected():
    with pytest.raises(ValueError, match="priority"):
        Patient("P-002", "INC", "red", "trauma", 0.0)


def test_invalid_service_rejected():
    with pytest.raises(ValueError, match="required_service"):
        Patient("P-003", "INC", "high", "surgery", 0.0)


def test_empty_id_rejected():
    with pytest.raises(ValueError, match="patient_id"):
        Patient("", "INC", "normal", "general", 0.0)

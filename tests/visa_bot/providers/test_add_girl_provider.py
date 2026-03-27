"""Protocol compliance tests for AddGirlProvider and VisaOcrProvider."""

from visa_bot.services.add_girl_service import AddGirlService
from visa_bot.services.passport_ocr import VisaPassportRecognizer
from visa_bot.services.protocols import GirlCreator, PassportPhotoRecognizer


class TestProviderCompliance:
    def test_add_girl_service_satisfies_protocol(self) -> None:
        assert issubclass(AddGirlService, GirlCreator)

    def test_recognizer_satisfies_protocol(self) -> None:
        assert issubclass(VisaPassportRecognizer, PassportPhotoRecognizer)

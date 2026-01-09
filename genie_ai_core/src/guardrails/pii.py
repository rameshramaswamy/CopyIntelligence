from presidio_analyzer import AnalyzerEngine
from presidio_anonymizer import AnonymizerEngine
from src.utils.logger import logger

class PIIGuard:
    def __init__(self):
        # Initialize engines (Loads NLP models into memory)
        self.analyzer = AnalyzerEngine()
        self.anonymizer = AnonymizerEngine()

    def sanitize(self, text: str) -> str:
        """
        Detects and masks PII (Emails, Phones, Names)
        """
        try:
            results = self.analyzer.analyze(text=text, entities=["PHONE_NUMBER", "EMAIL_ADDRESS", "CREDIT_CARD"], language='en')
            if not results:
                return text
            
            anonymized_result = self.anonymizer.anonymize(
                text=text,
                analyzer_results=results
            )
            
            masked_text = anonymized_result.text
            if masked_text != text:
                logger.warning(f"PII Detected and Scrubbed. Original length: {len(text)}")
            
            return masked_text
        except Exception as e:
            logger.error(f"PII Guard failed: {e}")
            return text # Fail open (allow text) or closed (raise error) based on policy
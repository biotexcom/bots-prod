from apps.call_bot.models.unitalk import CallData


class TestCallDataExtraFields:
    def test_extra_fields_preserved_in_dump(self) -> None:
        """Extra fields from Unitalk should survive model_dump()."""
        data = CallData.model_validate(
            {
                "id": 1,
                "from": "10884",
                "to": ["998901234567"],
                "secondsFullTime": 0,
                "secondsTalk": 0,
                "direction": "OUT",
                "newField": "surprise",
                "anotherField": 42,
            }
        )
        dumped = data.model_dump(by_alias=True)
        assert dumped["newField"] == "surprise"
        assert dumped["anotherField"] == 42

    def test_known_fields_still_work(self) -> None:
        """Typed fields still parsed correctly with extra="allow"."""
        data = CallData.model_validate(
            {
                "id": 1,
                "state": "ANSWER",
                "meta": "42:111",
                "from": "10884",
                "to": ["998901234567"],
                "secondsFullTime": 19,
                "secondsTalk": 9,
                "direction": "OUT",
                "cause": 16,
            }
        )
        assert data.state == "ANSWER"
        assert data.seconds_talk == 9
        assert data.cause == 16

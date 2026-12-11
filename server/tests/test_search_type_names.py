import unittest
from unittest.mock import AsyncMock, patch
import httpx
from app.search_type_names import english_type, translate_type_filters


class TypeTranslationTests(unittest.TestCase):
    def test_accents_plural_and_combined_types(self):
        for value, expected in {
            "ondin":"merfolk", "ONDINS":"merfolk", "Éphémère":"instant",
            "créature ondin sorcier":"creature merfolk wizard", "terrain de base":"land basic",
            "créature légendaire":"creature legendary", "Merfolk":"Merfolk",
        }.items():
            self.assertEqual(english_type(value),expected)

    def test_translate_only_type_filters(self):
        query = 't:"ondin" OR -type:ELFES o:"t:ondin" name:"Ondin" /t:ondin/'
        self.assertEqual(translate_type_filters(query),
            't:"merfolk" OR -type:elf o:"t:ondin" name:"Ondin" /t:ondin/')


class LiveTypeTranslationTests(unittest.IsolatedAsyncioTestCase):
    async def test_scryfall_receives_english_type_and_shares_cache(self):
        from app.search_page import _cache, scryfall_page
        _cache.clear()
        response=httpx.Response(200,json={"data":[],"has_more":False,"total_cards":0})
        with patch("app.search_page.httpx.AsyncClient.get",new=AsyncMock(return_value=response)) as fetch:
            await scryfall_page('t:ondin',1)
            await scryfall_page('t:merfolk',1)
        self.assertEqual(fetch.await_count,1)
        self.assertEqual(fetch.call_args.kwargs["params"]["q"],"t:merfolk")

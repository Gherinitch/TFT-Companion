import os
import asyncio
import httpx
import logging
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

class RiotAPIClient:
    def __init__(self):
        self.api_key = os.getenv("RIOT_API_KEY")
        if not self.api_key:
            raise ValueError("RIOT_API_KEY environment variable is required")
        self.headers = {"X-Riot-Token": self.api_key}
        self.client = httpx.AsyncClient(headers=self.headers, timeout=10.0)

    async def close(self):
        await self.client.aclose()

    async def _request(self, url, retries=3):
        """Internal request handler with 429 rate limit management and retries."""
        for attempt in range(retries):
            response = await self.client.get(url)
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 429:
                retry_after = int(response.headers.get("Retry-After", 10))
                logger.warning(f"Rate limited. Retrying after {retry_after} seconds...")
                await asyncio.sleep(retry_after)
            else:
                logger.error(f"API Error {response.status_code} for URL: {url} - {response.text}")
                response.raise_for_status()
                
        raise Exception(f"Max retries exceeded for URL: {url}")

    async def get_puuid_by_riot_id(self, game_name: str, tag_line: str, region: str = "americas") -> str:
        url = f"https://{region}.api.riotgames.com/riot/account/v1/accounts/by-riot-id/{game_name}/{tag_line}"
        data = await self._request(url)
        return data.get("puuid")

    async def get_tft_match_ids(self, puuid: str, region: str = "americas", count: int = 20) -> list:
        url = f"https://{region}.api.riotgames.com/tft/match/v1/matches/by-puuid/{puuid}/ids?count={count}"
        return await self._request(url)

    async def get_tft_match_details(self, match_id: str, region: str = "americas") -> dict:
        url = f"https://{region}.api.riotgames.com/tft/match/v1/matches/{match_id}"
        return await self._request(url)

    async def get_challenger_league(self, region: str = "na1") -> list:
        # League endpoints use platform routing (na1, euw1, kr)
        url = f"https://{region}.api.riotgames.com/tft/league/v1/challenger"
        data = await self._request(url)
        return data.get("entries", [])

    async def get_puuid_by_summoner_id(self, summoner_id: str, region: str = "na1") -> str:
        url = f"https://{region}.api.riotgames.com/tft/summoner/v1/summoners/{summoner_id}"
        data = await self._request(url)
        return data.get("puuid")
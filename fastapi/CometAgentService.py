import os

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import logging
import uvicorn
import openai
from datetime import datetime, timedelta
import asyncio

from cometdata import logic

def logger_setup():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)
logger = logger_setup()

try:
    open_ai_client = openai.OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    USE_LLM_CREDITS = True
except KeyError:
    open_ai_client = None
    USE_LLM_CREDITS = False
    logging.warning("OPENAI_API_KEY environment variable not set. OpenAI client will not be initialized.")


app = FastAPI(
    title="Comet Agent Service",
    description="A FastAPI service for handling Comet Agent requests.",
    version="1.0.0",
)

async def fetch_nasa_horizons_comet_data():
    url = "https://ssd.jpl.nasa.gov/api/horizons.api"
    start_time = (datetime.utcnow() - timedelta(days=7)).strftime("%Y-%m-%d")
    stop_time = datetime.utcnow().strftime("%Y-%m-%d")

    params = {
        "format": "json",  # Request JSON response
        "COMMAND": "'DES=1004083'",  # Target comet with encoding
        "OBJ_DATA": "NO",  # Skip huge metadata block
        "MAKE_EPHEM": "YES",  # Required to generate the table
        "EPHEM_TYPE": "OBSERVER",  # Geocentric perspective
        "CENTER": "'500@399'",  # Earth (Geocentric)
        "START_TIME": start_time,  # Dynamic start date
        "STOP_TIME": stop_time,  # Dynamic end date
        "STEP_SIZE": "'1 d'",  # Daily steps
        "QUANTITIES": "'1,9,20,23,24,29'",  # RA/DEC, Mag, Range
        "CSV_FORMAT": "YES",  # Output the table in CSV for easy parsing
        # "APPLY_SETTINGS": "YES"
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        # httpx handles URL encoding of the dictionary keys/values automatically
        response = await client.get(url, params=params)
        response.raise_for_status()

        # This will return the JSON response containing the ephemeris table data in CSV format
        return response.json()


if __name__ == "__main__":
    # uvicorn.run(app, host="
    horizons_response = asyncio.run(fetch_nasa_horizons_comet_data())
    logger.info(horizons_response)

    horizons_data = horizons_response.get('result', '')

    comet_analysis = logic.analyze_comet_data(horizons_data) #, open_ai_client, use_llm_credits=USE_LLM_CREDITS)

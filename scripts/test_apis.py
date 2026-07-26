import asyncio
from src.ingestion.tasks.api_clients import OpenFDAClient, RxNormClient


async def test_apis():
    print("Testing openFDA API...")
    client = OpenFDAClient()
    try:
        r = await client.get_recalls(limit=2)
        results = r.get("results", [])
        print(f"  Recalls: {len(results)} records fetched")
        if results:
            print(f"  Sample: {results[0].get('recall_number', 'N/A')}")
    except Exception as e:
        print(f"  Error: {e}")
    finally:
        await client.close()

    print("\nTesting RxNorm API...")
    rxnorm = RxNormClient()
    try:
        rxcuis = await rxnorm.get_rxcui("aspirin")
        print(f"  Aspirin RxCUIs: {rxcuis}")
    except Exception as e:
        print(f"  Error: {e}")
    finally:
        await rxnorm.close()

    print("\nTesting openFDA Shortages...")
    client = OpenFDAClient()
    try:
        r = await client.get_drug_shortages(limit=2)
        results = r.get("results", [])
        print(f"  Shortages: {len(results)} records fetched")
        if results:
            print(f"  Sample: {results[0].get('drug_name', 'N/A')}")
    except Exception as e:
        print(f"  Error: {e}")
    finally:
        await client.close()

    print("\nAll API tests completed!")


if __name__ == "__main__":
    asyncio.run(test_apis())

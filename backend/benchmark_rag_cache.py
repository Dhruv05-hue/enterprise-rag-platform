
import json
import time
import getpass
import statistics
import urllib.request
import urllib.error


BASE_URL = "http://127.0.0.1:8000"
DOCUMENT_ID = 13

HIT_QUESTION = "What academic information is recorded in this certificate?"

MISS_QUESTIONS = [
    "Which personal and family details are recorded in this certificate?",
    "What attendance, progress and conduct information is included?",
    "Which school and examination identifiers are recorded?"
]


def send_rag_request(token: str, question: str):

    url = f"{BASE_URL}/api/v1/rag/query"

    payload = {
        "document_id": DOCUMENT_ID,
        "question": question
    }

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST"
    )

    start_time = time.perf_counter()

    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            result = json.loads(response.read().decode("utf-8"))
            status_code = response.status

    except urllib.error.HTTPError as error:
        error_body = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"API returned HTTP {error.code}: {error_body}"
        )

    except urllib.error.URLError as error:
        raise RuntimeError(f"API connection failed: {error.reason}")

    elapsed = time.perf_counter() - start_time

    return {
        "status": status_code,
        "elapsed": elapsed,
        "insufficient_context": result.get("insufficient_context")
    }


def main():

    token = getpass.getpass("Enter your access token: ").strip()

    if not token:
        print("Access token cannot be empty.")
        return

    print("\nPreparing cache benchmark...")

    try:
        # Warm the cache. This request is not included in measurements.
        warmup = send_rag_request(token, HIT_QUESTION)

        if warmup["status"] != 200:
            print("Warm-up request failed.")
            return

        if warmup["insufficient_context"]:
            print("Warm-up returned insufficient context. Stop benchmark.")
            return

        print("Cache warm-up successful.")

        # Measure cache hits.
        hit_times = []

        print("\n--- CACHE HIT TESTS ---")

        for i in range(3):
            result = send_rag_request(token, HIT_QUESTION)

            if result["insufficient_context"]:
                print("Unexpected insufficient-context response.")
                return

            hit_times.append(result["elapsed"])

            print(
                f"Hit {i + 1}: "
                f"{result['elapsed']:.3f} seconds"
            )

        # Measure cache misses using unique questions.
        miss_times = []

        print("\n--- CACHE MISS TESTS ---")

        for i, question in enumerate(MISS_QUESTIONS):

            result = send_rag_request(token, question)

            if result["insufficient_context"]:
                print(
                    f"Miss {i + 1} returned insufficient context. "
                    "Excluding it from the comparison."
                )
                continue

            miss_times.append(result["elapsed"])

            print(
                f"Miss {i + 1}: "
                f"{result['elapsed']:.3f} seconds"
            )

        if not hit_times or not miss_times:
            print("\nNot enough successful measurements.")
            return

        avg_hit = statistics.mean(hit_times)
        avg_miss = statistics.mean(miss_times)

        improvement = (
            (avg_miss - avg_hit) / avg_miss
        ) * 100

        speedup = avg_miss / avg_hit if avg_hit else float("inf")

        print("\n========== BENCHMARK RESULTS ==========")

        print(f"Average cache hit:  {avg_hit:.3f} seconds")
        print(f"Average cache miss: {avg_miss:.3f} seconds")

        print(f"Latency reduction:  {improvement:.2f}%")
        print(f"Speed improvement:  {speedup:.2f}x")

        print("=======================================")

    except RuntimeError as error:
        print(f"\nBenchmark stopped: {error}")


if __name__ == "__main__":
    main()

from pricing_config import (
    INPUT_PRICE_PER_MILLION,
    OUTPUT_PRICE_PER_MILLION,
    USD_TO_INR
)


def calculate_cost(input_tokens, output_tokens):

    input_cost_usd = (
        input_tokens * INPUT_PRICE_PER_MILLION / 1_000_000
    )

    output_cost_usd = (
        output_tokens * OUTPUT_PRICE_PER_MILLION / 1_000_000
    )

    total_usd = input_cost_usd + output_cost_usd

    return {
        "input_cost_inr": round(input_cost_usd * USD_TO_INR, 6),
        "output_cost_inr": round(output_cost_usd * USD_TO_INR, 6),
        "total_cost_inr": round(total_usd * USD_TO_INR, 6)
    }
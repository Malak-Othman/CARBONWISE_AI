# MP8 Optimization Methodology

## Framework

Optimization requests accept:

- One of five explicit objectives.
- Decision variables with lower/upper bounds.
- Engineering constraints.
- A scientific approval object.
- An optional process scenario identifier.

The interface reserves SLSQP and differential evolution approaches for future verified executable process models. No function, coefficient, constraint, or result is inferred from an incomplete request.

## Blocking gate

An optimization remains blocked unless all of these are explicitly approved:

- A validated process model
- An approved objective
- Verified decision bounds
- Approved constraints
- A declared validation domain

Approval alone is insufficient: an executable, source-verified process correlation or model is also required.

## Scientific limitations

The platform does not optimize from the Gibson 2015 laboratory records, generic adsorbent properties, invented process coefficients, or current project gaps. A blocked result is a valid response and must not be represented as an engineering recommendation.

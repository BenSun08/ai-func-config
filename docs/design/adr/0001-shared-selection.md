# Keep one selection engine and separate order evidence from reference answers

The desktop already invokes the same discovery, planning and independent checks as the service. We will accept native inputs through versioned readers, decide applicability before revision choice and preserve a common validation boundary. This retains the model-free path and lets a model propose additional evidence before planning without giving it authority over the result.

## Considered options

- Converting everything into the existing template is a useful compatibility control. It loses native scope, behavior and traceability if adopted as the primary authoring format.
- Asking a model to produce an entire order first makes omissions hard to account for and leaves the offline path with different decision semantics.

## Consequences

Keep reference alignment in evaluation. A mismatched reference version must never add a candidate to the production library. Retain decisions outside a blocked component only when independence is provable. This requires explicit cross-group constraints and a fresh whole-order check before confirmation.

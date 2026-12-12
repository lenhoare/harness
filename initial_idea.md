# A model-specific coding harness
## The idea
Build a coding agent harness specifically optimised for the unmodified Qwen4-35B-A3B model, rather than attempting to adapt the model to an existing general-purpose harness through LoRA or further training.
The premise is that a model's practical effectiveness as a coding agent depends not only on its intelligence, but also on the environment in which it operates. Existing harnesses must accommodate many different models, each with different strengths, weaknesses and behavioural characteristics. A bespoke harness need not make those compromises.
Rather than bending the model to fit the harness, **bend the harness to fit the model**.
## Context
I have developed a specialised inference engine for this model on my RTX 3060 12GB, currently achieving 168.1 tokens/sec in greedy decoding and 155.1 tokens/sec in sampled decoding. Specialising the engine to a particular model and hardware configuration has produced substantial performance improvements over general-purpose alternatives.
I want to explore whether the same principle can be applied one level higher, to the agent harness itself. There is already work on training LoRA adapters to make Qwen more effective within existing coding harnesses. This project explores the inverse approach, preserving the original model weights and existing inference performance.
## Objective
Produce a genuinely useful, high-performance coding agent for everyday software engineering, capable of working both independently and under the direction of a frontier model.
The aim is to extract as much practical capability as possible from the existing model: improve task completion, reliability, efficiency and effective autonomy, while reducing unnecessary reasoning, wasted tokens, repeated mistakes and unproductive work.
The model should remain unchanged. The harness is the variable to be optimised. There should be no assumption that the conventions or architecture of existing coding harnesses are optimal for this particular model.
## What constitutes success
Success is not merely a novel harness or an interesting research result. It is a demonstrably better coding agent than the same unmodified model running in established general-purpose harnesses, and ideally one that is competitive with harness-specific LoRA variants.
The primary measure is useful, correctly completed engineering work per unit of elapsed time. Task success rate, correctness, token consumption, reliability and the amount of human or frontier-model intervention required are also important. Improvements should generalise to unfamiliar tasks rather than simply optimise performance on a particular benchmark.
The ultimate deliverable should be a practical tool I want to use every day, not just a benchmark demonstration.
## Design freedom
The implementation, architecture and experimental approach are deliberately left open. Investigate the model's actual behaviour and let evidence guide the design. Challenge existing assumptions about what a coding harness should do and what should be delegated to the model.
The guiding principle is that the model already possesses substantial intelligence. The challenge is to create the environment in which it can exercise that intelligence most effectively.
## Initial stuff
The engine isn't quite finished and I have lots of credits to use today.  So we will work using the same model via an external procider for now.  I should have provided a .env with connection details.
 Use OpenAI (`/v1/chat/completions`)
 
Preserve `reasoning_content` (if the provider splits thinking out of `content`) and keeps tool definitions + system prompt strictly static at the top so prefix caching hits on every turn.
Engine repo is at lenhoare/ruby if you need to look at how that works but that's a separate project DO NOT make any changes to it.  Also it's unfinished but not far away. 
Displaying initial_idea.md.

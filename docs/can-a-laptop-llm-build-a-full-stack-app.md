# Can a Laptop LLM Build a Full-Stack App?

*November 2026*

On November 20, Thinking Machines Lab, a US company, released Inkling 2 Mini. The lab reported that it solved 48.2% of the software engineering tasks on DeepSWE v1.1, ahead of the other open-weight models under 100 billion parameters in its comparison. The demo was harder to forget. On a flight, the researchers opened a MacBook Pro and used the model to build a playable flight simulator while the laptop was offline. [Thinking Machines’ launch post](https://thinkingmachines.ai/news/inkling-2-mini/)

I had a less glamorous job in mind. Could a model running on my Windows laptop take a written brief and build a full-stack app that someone else could sign into and use? That was the proof of concept behind ProcureFlow. Purchasing has a useful property for an experiment like this. If two people manage to spend the same money, somebody is going to notice.

My laptop has a GeForce RTX 5080 Laptop GPU with 16 GB of video memory. I ran a compressed, four-bit version of Inkling through llama.cpp. Claude Code ran in a Linux virtual machine, edited the files, and ran the tests. When it needed the model, it called the laptop over my local network. That let me put the same setup back to work when I wanted a security review or another round of fixes. [Build setup](local-llm-case-study.md)

## Could a laptop model have built this a year ago?

In **November 2025**, my answer was no. Models like gpt-oss-20b could run on a laptop with 16 GB of memory. What I wanted was to hand a coding agent a brief and get back an app I could open in a browser and use. In my experience, the local models available then couldn’t take a project that far. [OpenAI’s gpt-oss release](https://openai.com/index/introducing-gpt-oss/)

I kept an eye on that question through 2026. Qwen3.5-9B supported tool calling in **March (Q1)**. By **June (Q2)**, Google showed how to connect Gemma 4 12B to a coding agent on a laptop. In **September (Q3)**, a compressed version of Bonsai 2 27B brought the model weights down to about 5.9 GB. Each release gave me more options for what I could run locally. Through September, though, I still couldn’t get a local model to carry a full-stack build from brief to deployment. [Qwen’s model card](https://huggingface.co/Qwen/Qwen3.5-9B) · [Google’s laptop guide](https://developers.googleblog.com/bringing-gemma-4-12b-to-your-laptop-unlocking-local-agentic-workflows-with-google-ai-edge/) · [PrismML’s September release](https://prismml.com/news/bonsai-2-27b)

That history is why Inkling 2 Mini caught my attention in **November 2026**. Its coding results gave me a reason to try again. This time I supplied the purchasing rules, asked for a security review, and decided when to deploy. With that direction, the agent built ProcureFlow and got it running on my network. I finally had something I could hand to someone else and say, “Try putting a purchase through.”

## What I got for a purchasing brief

The agent built a React interface, a FastAPI backend, and a SQLite database. One test made the whole exercise worthwhile for me. Twenty-five simulated employees each tried to spend ₹59,000 from the same ₹4 lakh budget at once. You can work out the answer on paper. Six purchases should go through and leave ₹46,000. That’s exactly what happened. [Project brief](../prompt.md) · [Budget test](../reports/performance.md)

I asked for a security review. It turned out the browser could tell the server how much tax to charge. The agent moved that calculation to the server. Once I approved deployment, the app ran in a Docker container on my local network. The deployed app handled a login and fetched a quote from the mock supplier. All nine saved quotes were still there after a restart. For a team wondering whether an internal tool is worth building, that’s a prototype you can hand to the person who does the job. [Security fixes](../reports/security-remediation-progress.md) · [Deployment checks](../reports/docker-packaging-progress.md)

## Would you buy the monitor arms?

Suppose you need ten. One supplier offers ten in stock for ₹40,155.75. Another quotes ₹9,014.40 for **one** and says it’s out of stock. ProcureFlow gave both quotes a green “Success” label and awarded “Best price” to the second supplier. A buyer following that recommendation would still need ten monitor arms. [Supplier walkthrough](local-llm-case-study.md#a-supplier-recommendation-that-compares-unequal-orders)

![ProcureFlow marks both quotes as successful and picks the supplier quoting one arm over the supplier quoting ten](images/local-llm-case-study/supplier-comparison.png)

All 92 backend tests and 35 frontend unit tests had passed. The comparison test explains how. It looked at the totals the app returned and expected the smallest one to win. The browser test fetched a quote and never clicked **Compare quotes**. Neither asked the question a buyer would ask first. Can this supplier fill my order? [Comparison test](../backend/tests/test_supplier.py#L137-L152) · [Browser test](../frontend/e2e/quotations.spec.ts#L4-L27)

I’d use this setup again for a first build. A developer with a laptop like mine can take an idea far enough for a colleague to sit down, try it, and point to the exact decision the software gets wrong. Before putting a purchasing budget behind this one, I’d want a buyer to work through real quotes and I’d move the database onto storage that survives replacing the container. The laptop got me to the point where I could have that conversation with a working app on the screen. [Deployment details](../reports/docker-packaging-progress.md)

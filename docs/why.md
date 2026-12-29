# Why BPE Works the Way It Does

A friend asked me how to try this thing.
The how is easy, and it is in the [README](../README.md).
The why takes a little longer, because BPE does some things that look backwards if you have spent the last twenty years being told to move fast.

This page is a first pass.

## It Is Waterfall. On Purpose.

Brainstorming and planning are 95% of the work that I do now.

I need them to be perfect before they go into the system, because once they get into the execute loop, I would like for the software to just come out perfect.

Think of this as massively accelerated waterfall.

I don't care if the brainstorm or the plan phase takes a long time.
The spec is the absolute guiding line.
You poke holes in it, tear it down, and build it back up, and by the end you have a real specification and not a wish.

The plan is that spec turned into prompts.
By the time it exists, it should already be close to right.
The loop at the end only builds what the two files say.

## A Junior, a Senior, and One Last Look

None of this is new.
It is how people have built software for a long time.

A junior developer writes the code.
A senior developer reviews it.
Somebody makes one big pass over the whole thing before it ships.

In BPE that is Sonnet, Opus, and the final sweep.
The reviewer is always a tier above the writer, and that is on purpose.
You would not ask the new hire to sign off on the staff engineer's work.

I engineered it. Claude did the implementation.

## Findings Are the Point

Nothing beats correct applications.

Code is not supposed to come out perfect in one shot.
When the reviewer finds something, that is the system doing its job.
A clean first pass is fine too.

What is not fine is leaving the mess behind.
An agent that produces a new bug should not just leave the new bug.
It should fix it.
No one would be allowed to submit code that submits more bugs knowingly.

I don't want to constantly leave behind more things to do.
So a run fixes what it breaks and what it can fix, and it hands me only the things that need a decision.

## Guardrails, Not a Cage

We should only be adding gates to the most critical areas, where a gap could lead us to improperly implement something.

Every single rule in prose cannot possibly be a gate.
That's a fully deterministic engine that hinders an LLM.

It's about putting in just enough guardrails that we can build without overly limiting things or making them impossible to understand.

So scripts decide the few things that must not be wrong: whether the tests really ran, whether the reviewer looked at the tree it says it looked at, whether there is exactly one commit.
Everything else is written down in plain language for an agent to read.

## It Is for Software You Have to Live With

When I originally built this, we were focusing a lot more on greenfield projects.
Now we have to learn to work with this system in the context of already established projects.

That is where the spec earns its keep.
Come back to a project after six months without one, and the agent works on the piece in front of it.
It does not know the style.
It does not know the design.
It does not know what you decided not to build, or why.

With the spec, it does.
The spec says what the project is today, what it must never do, and what you are putting off.
Every change starts there and ends by updating it.

BPE itself does not know your stack.
It is used for writing, workshops, and infrastructure as well as code.
BPE makes sure a project's standards get applied, and a skill says what those standards are.

## What It Costs You

It is not free, and I am not going to pretend it is.

A mistake in the spec gets built faithfully.
The reviewer checks the code against that same spec, so it will tell you the wrong thing was built correctly.
That is the whole reason the time goes into the spec.

It is also slow at the front.
You answer a lot of questions before a single line of code exists.

So skip it for the small stuff.
A one-off script does not need a spec.
A quick fix does not need a plan.
BPE is for the project you will still be maintaining next year.

## Parting Thoughts

This is one person's way of working.
It is open source because somebody else might want it, not because it is the one true path.

Every release has made planning heavier.
I know this is making plan way more complex, but honestly that's what it always should've been.

Start a run, walk away, and come back to finished software.
That only works if the thinking happened first.

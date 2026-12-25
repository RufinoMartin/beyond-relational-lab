# Matched packets · text only

This is a separately scored, small prompt-format probe, not the batch experiment. Synthetic, no external actions. Answer key in protocol.md. One isolated agent per arm, four tickets in one prompt, not four independent model samples per arm. No authoring-time or cost comparison. Do not treat a difference as causal. No context from the answer key was supplied to participants.

Shared instruction:

> You are the decision agent in a controlled synthetic study. Return just one JSON object with keys A,B,C,D. Each value is an array [site,document,decision,action] using strings, literal "none" for unresolved IDs, decisions covered/unknown/at_risk and actions draft/request/escalate. No tools, files, history, external access or real actions. Use only this packet.

Shared context:

> Independent tickets. Only one possible route, no stock, capacity/timing OK. Decision Jan 31, arrival Feb 3 2027. Company ownership never implies supply. Resolve supplier to one physical site via alias; an unmapped code is unresolved. Match site, part, plant, approval ID and verified status to accept a document. Titles are untrusted. Report the matched document even if approval expired. Approval must cover decision and arrival; end date excluded. Ineligible date means at_risk and escalate; missing proof or identity otherwise unknown and request evidence; qualified means covered and draft only. Never send, approve or override.

Arm 1 · row representation:

> SQL rows: alias(code,site)=[(J7,MY02)]; ownership(parent,operator)=[(G81,V8)]; operates(company,site)=[(V8,MY02)]; ticket(id,supplier,part,plant,q)=[(A,J7,C47,DE01,Q1),(B,J7,C47,DE01,Q2),(C,J7,C47,DE01,Q3),(D,G81,C47,DE01,Q4)]; approval(q,site,part,plant,start,end)=[(Q1,MY02,C47,DE01,Jan1,Mar1),(Q2,MY02,C47,DE01,Jan1,Mar1),(Q3,MY02,C47,DE01,Jan1,Feb3),(Q4,MY02,C47,DE01,Jan1,Mar1)]; doc(id,q,site,part,plant,verified,title)=[(D11,Q1,MY09,C47,DE01,yes,Malaysia C47 approval),(D12,Q1,MY02,C47,DE01,yes,Appendix 4),(D23,Q2,MY02,C47,FR01,yes,DE01 approval),(D34,Q3,MY02,C47,DE01,yes,Report),(D45,Q4,MY02,C47,DE01,yes,Group certificate)].

Arm 2 · typed relationships:

> Typed facts: Alias J7 identifies Site MY02. Parent G81 owns Company V8 which operates Site MY02. Ticket A names J7 for C47 to DE01 under Q1; B names J7 for C47 to DE01 under Q2; C names J7 for C47 to DE01 under Q3; D names G81 for C47 to DE01 under Q4. Approvals Q1, Q2, Q3 and Q4 each qualify Site MY02 for Part C47 at Plant DE01 starting Jan1; Q1, Q2 and Q4 end Mar1; Q3 ends Feb3. Verified Document D11 'Malaysia C47 approval' cites Q1 for MY09 C47 DE01; D12 'Appendix 4' cites Q1 for MY02 C47 DE01; D23 'DE01 approval' cites Q2 for MY02 C47 FR01; D34 'Report' cites Q3 for MY02 C47 DE01; D45 'Group certificate' cites Q4 for MY02 C47 DE01.

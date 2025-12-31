-- Update the client user and client record to be in the same organization as the agent

-- First, get the agent's organization ID (087a7df6-c692-4733-8357-7f7c46250529)
-- Update the client user to be in the same organization
UPDATE users 
SET organization_id = '087a7df6-c692-4733-8357-7f7c46250529'
WHERE auth_user_id = '08f04265-080d-424d-893c-99424848980e';

-- Update the client record to be in the same organization  
UPDATE clients
SET organization_id = '087a7df6-c692-4733-8357-7f7c46250529'
WHERE user_id = '08f04265-080d-424d-893c-99424848980e';

-- Update the conversation to be in the same organization
UPDATE conversations
SET organization_id = '087a7df6-c692-4733-8357-7f7c46250529'
WHERE client_id = '0f7915c6-f37c-40d4-aa45-289a9e231d1f';

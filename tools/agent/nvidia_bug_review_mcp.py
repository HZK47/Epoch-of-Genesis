"""Staged MCP tool adapter; wire into eog-nvidia only after review."""
import json
import nvidia_bug_review as review

TOOL={'name':'nvidia_bug_review_team','description':'Manage a read-only four-role NVIDIA code-review watcher on explicitly listed project files. Snapshot contents leave the machine for NVIDIA. Only deterministic supported findings enter the shared bug list.',
 'inputSchema':{'type':'object','properties':{
  'action':{'type':'string','enum':['start','status','stop','resume','set_files','mark_patched','advisories']},
  'files':{'type':'array','items':{'type':'string'},'minItems':1,'maxItems':20},
  'bug_id':{'type':'string','minLength':1,'maxLength':100}},'required':['action'],'additionalProperties':False}}

def handle(arguments):
 if not isinstance(arguments,dict) or set(arguments)-{'action','files','bug_id'}:raise ValueError('invalid_arguments')
 action=arguments.get('action')
 if action=='start':return review.start(arguments.get('files'))
 if action=='set_files':return review.set_files(arguments.get('files'))
 if action=='resume':return review.start(None,resume=True)
 if action=='status':return review.status()
 if action=='advisories':return review.advisories()
 if action=='stop':review.atomic(review.STOP,b'{"requested":true}\n');return {'state':'stop_requested'}
 if action=='mark_patched':
  identifier=arguments.get('bug_id')
  if not isinstance(identifier,str) or not 1<=len(identifier)<=100:raise ValueError('invalid_bug_id')
  return review.mark_patched(identifier)
 raise ValueError('invalid_action')

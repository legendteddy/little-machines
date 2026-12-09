import {failureRecord, problem, runOperation, prepareLabOperation} from './operations.mjs';
self.onmessage = async ({data}) => {
  if(data?.kind==='prepare'){
    try{await prepareLabOperation(data.operation,data.asset);self.postMessage({kind:'ready'});}
    catch(error){self.postMessage({kind:'prepare-failed',error:problem(error)});}
    return;
  }
  const start=performance.now();
  try {
    const result=await runOperation(data,'browser-worker');
    const buffers=[result.output.buffer];
    if(result.preview && result.preview!==result.output) buffers.push(result.preview.buffer);
    self.postMessage({result},buffers);
  } catch(error) {
    self.postMessage({error:problem(error),record:failureRecord(data,'browser-worker',error,{elapsedMs:performance.now()-start})});
  }
};

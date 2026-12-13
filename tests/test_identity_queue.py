import pytest
from test_identity import SUBMISSION, reviewer

pytestmark = [pytest.mark.security, pytest.mark.integration]


def test_identity_queue_purpose_details_and_requirement_request(client, auth, reviewer):
    assert client.get('/v1/admin/identity?purpose=sandbox_capture').status_code == 401
    assert client.get('/v1/admin/identity?purpose=sandbox_capture',headers=auth).status_code == 403
    assert client.get('/v1/admin/identity?purpose=marketing',headers=reviewer).status_code == 422
    assert client.post('/v1/identity/submit',headers=auth,json=SUBMISSION).status_code == 200
    queue=client.get('/v1/admin/identity?purpose=sandbox_capture',headers=reviewer).json()
    assert len(queue)==1
    merchant=queue[0]['merchant_id']
    assert not {'individual_reference','ownership_reference','email'} & queue[0].keys()
    path='/v1/admin/identity/'+merchant
    assert client.get(path+'?purpose=sandbox_capture',headers=auth).status_code==403
    assert client.post(path+'/review',headers=reviewer,json={'action':'assign','reason':'Synthetic assignment'}).status_code==200
    response=client.post(path+'/review',headers=reviewer,json={'action':'request_information','reason':'Missing ownership reference','requirements':['synthetic_ownership']})
    assert response.status_code==200
    assert response.json()['requirements']==['synthetic_ownership']
    detail=client.get(path+'?purpose=sandbox_capture',headers=reviewer).json()
    assert len(detail['history'])==3
    assert detail['history'][-1]['reason']=='Missing ownership reference'
    assert client.post(path+'/review',headers=reviewer,json={'action':'request_information','reason':'Synthetic invalid request','requirements':['real_document']}).status_code==422
